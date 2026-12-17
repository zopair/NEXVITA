"""Regression tests for the `nexvita-immune` command line tool.

Every test drives the real entry point (`cli.main`) against a temporary
workspace, so the assertions cover the user-facing behaviour: exit codes,
configuration handling, the baseline that `init` establishes, incident
reports, and the guarantee that no process survives the command.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

from nexvita_immune import cli
from nexvita_immune.runtime_agent import agent_dir, heartbeat_path
from nexvita_immune.runtime_supervisor import count_marked_processes

COMMANDS = ("doctor", "init", "inspect", "run", "status", "test", "report", "stop")


def run_cli(*argv: str) -> int:
    return cli.main(list(argv))


@pytest.fixture()
def workspace(tmp_path: Path) -> Path:
    path = tmp_path / "lab"
    assert run_cli("init", "--workspace", str(path)) == cli.EXIT_OK
    return path


def read_config(workspace: Path) -> dict:
    return json.loads((workspace / cli.CONFIG_FILENAME).read_text(encoding="utf-8"))


# -- help, version, usage ---------------------------------------------------
@pytest.mark.parametrize("command", COMMANDS)
def test_every_command_has_help(command: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(command, "--help") == cli.EXIT_OK
    out = capsys.readouterr().out
    assert command in out
    assert "--workspace" in out or command in {"doctor", "test"}


def test_top_level_help_lists_every_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("--help") == cli.EXIT_OK
    out = capsys.readouterr().out
    for command in COMMANDS:
        assert command in out


def test_version_is_reported(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("--version") == cli.EXIT_OK
    assert cli.TOOL_VERSION in capsys.readouterr().out


def test_unknown_command_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    # argparse would exit 2; the tool documents 1 as its usage error and maps it.
    assert run_cli("frobnicate") == cli.EXIT_USAGE
    assert "invalid choice" in capsys.readouterr().err


def test_module_entry_point_runs() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "nexvita_immune.cli", "--version"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert completed.returncode == 0
    assert cli.TOOL_VERSION in completed.stdout


def test_console_script_is_declared() -> None:
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    assert 'nexvita-immune = "nexvita_immune.cli:main"' in text


# -- doctor -----------------------------------------------------------------
def test_doctor_reports_capabilities_and_container(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("doctor") == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "pidfd" in out
    assert "systemd" in out
    assert "container" in out


def test_doctor_json_is_parseable(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("doctor", "--json") == cli.EXIT_OK
    out = capsys.readouterr().out
    payload = json.loads(out[out.index("{"):])
    assert payload["python_version"]
    assert payload["uid"] >= 0


# -- init -------------------------------------------------------------------
def test_init_creates_config_and_baseline(workspace: Path) -> None:
    config = read_config(workspace)
    assert config["monitored_files"] == ["policy.json", "state.json"]
    assert config["tool"] == cli.TOOL_NAME
    manifest = json.loads((workspace / ".immune" / "baseline.json").read_text(encoding="utf-8"))
    assert len(manifest["entries"]) == 2
    clean_copy = workspace / ".immune" / "clean-copy" / "files"
    assert (clean_copy / "policy.json").is_file()
    assert (clean_copy / "state.json").is_file()


def test_init_refuses_to_overwrite_without_force(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("init", "--workspace", str(workspace)) == cli.EXIT_USAGE
    assert "--force" in capsys.readouterr().err


def test_init_force_rebuilds_the_baseline(workspace: Path) -> None:
    policy = agent_dir(workspace) / "policy.json"
    policy.write_text('{"changed": true}\n', encoding="utf-8")
    assert run_cli("init", "--workspace", str(workspace), "--force") == cli.EXIT_OK
    manifest = json.loads((workspace / ".immune" / "baseline.json").read_text(encoding="utf-8"))
    entry = next(item for item in manifest["entries"] if item["relative_path"] == "policy.json")
    import hashlib

    assert entry["sha256"] == hashlib.sha256(policy.read_bytes()).hexdigest()


def test_init_rejects_a_monitored_file_that_does_not_exist(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "lab"
    assert run_cli("init", "--workspace", str(path), "--file", "missing.json") == cli.EXIT_USAGE
    assert "missing.json" in capsys.readouterr().err


def test_init_rejects_a_workspace_that_is_a_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    target = tmp_path / "not-a-dir"
    target.write_text("x", encoding="utf-8")
    assert run_cli("init", "--workspace", str(target)) == cli.EXIT_USAGE
    assert "not a directory" in capsys.readouterr().err


# -- inspect, status, report, stop -----------------------------------------
def test_inspect_shows_baseline_and_chain(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("inspect", "--workspace", str(workspace)) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "baseline" in out
    assert "chain       : intact" in out
    assert "evidence    : 0 record(s)" in out


def test_commands_need_an_initialised_workspace(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    missing = tmp_path / "nothing-here"
    for command in ("inspect", "run", "status", "report", "stop"):
        assert run_cli(command, "--workspace", str(missing)) == cli.EXIT_USAGE, command
        assert "immunity.json" in capsys.readouterr().err, command


def test_status_without_incidents(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("status", "--workspace", str(workspace)) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "monitoring  : policy.json, state.json" in out
    assert "incidents   : 0" in out


def test_report_without_any_incident_is_a_usage_error(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("report", "--workspace", str(workspace)) == cli.EXIT_USAGE
    assert "no incidents recorded" in capsys.readouterr().err


def test_stop_with_nothing_registered_is_safe(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("stop", "--workspace", str(workspace)) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "stopped     : 0 registered process(es)" in out
    assert count_marked_processes(workspace) == 0


# -- run --------------------------------------------------------------------
def test_run_without_a_fault_reports_no_action(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("run", "--workspace", str(workspace), "--duration", "0.2") == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "detection   : no fault" in out
    assert "status      : NO_ACTION" in out
    assert count_marked_processes(workspace) == 0
    assert heartbeat_path(workspace).is_file()


@pytest.mark.parametrize("fault", ["policy_modified", "policy_deleted", "state_corrupted"])
def test_run_recovers_from_an_injected_fault(workspace: Path, fault: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("run", "--workspace", str(workspace), "--fault", fault, "--incident", "INC-T1") == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "status      : PASSED" in out
    assert "identity verified=True" in out
    assert "health      : passed" in out
    assert count_marked_processes(workspace) == 0
    report = json.loads((workspace / ".immune" / "incidents" / "INC-T1.json").read_text(encoding="utf-8"))
    assert report["restart_count"] >= 1
    assert report["evidence_sha256"]
    assert report["extra_notes"]["primary_status"] == "PASSED"


def test_run_detects_tampering_without_an_injected_fault(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (agent_dir(workspace) / "policy.json").write_text('{"tampered": true}\n', encoding="utf-8")
    assert run_cli("run", "--workspace", str(workspace), "--incident", "INC-T2") == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "policy_modified" in out
    assert "status      : PASSED" in out


def test_run_refuses_a_configuration_that_diverges_from_the_baseline(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = read_config(workspace)
    config["monitored_files"] = ["policy.json"]
    (workspace / cli.CONFIG_FILENAME).write_text(json.dumps(config), encoding="utf-8")
    assert run_cli("run", "--workspace", str(workspace)) == cli.EXIT_USAGE
    assert "trusted baseline" in capsys.readouterr().err


def test_run_with_report_only_containment_never_signals_the_process(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        run_cli("init", "--workspace", str(workspace), "--force", "--containment", "report_only")
        == cli.EXIT_OK
    )
    code = run_cli("run", "--workspace", str(workspace), "--fault", "policy_modified", "--incident", "INC-T3")
    assert code == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "policy      : report_only" in out
    assert "containment : not signalled (report_only)" in out
    assert "restart     : 0 attempt(s)" in out
    assert "status      : PASSED" in out
    report = json.loads((workspace / ".immune" / "incidents" / "INC-T3.json").read_text(encoding="utf-8"))
    assert report["containment_results"]["primary_cycle"] is None
    assert report["extra_notes"]["containment_policy"] == "report_only"
    decisions = report["extra_notes"]["stop_decisions"]
    # The only signal left is the cleanup stop of the process this tool started,
    # and that stop must still have verified the identity it recorded.
    assert all(item["identity_verified"] for item in decisions)
    assert all(item["used_pidfd"] for item in decisions)
    assert report["restart_count"] == 0
    assert report["extra_notes"]["primary_checks"]["process_contained"] is None
    assert count_marked_processes(workspace) == 0


def test_incident_report_has_a_timeline_attempts_and_final_state(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli("run", "--workspace", str(workspace), "--fault", "policy_modified", "--incident", "INC-T6") == cli.EXIT_OK
    report = json.loads((workspace / ".immune" / "incidents" / "INC-T6.json").read_text(encoding="utf-8"))
    stages = [item["stage"] for item in report["timeline"]]
    assert stages[0] == "run started"
    assert stages[-1] == "run finished"
    for expected in ("fault detected", "evidence captured", "process contained", "files restored",
                     "repaired state verified", "process restarted", "health verified"):
        assert expected in stages, expected
    offsets = [item["offset_ms"] for item in report["timeline"]]
    assert offsets == sorted(offsets)
    assert [item["attempt"] for item in report["restart_attempts"]] == [1]
    assert report["restart_attempts"][0]["health_verified"] is True
    final = report["extra_notes"]["final_process_state"]
    assert final["stopped"] is True
    assert final["identity_verified"] is True
    assert final["orphans"] == 0


# -- report -----------------------------------------------------------------
def test_report_prints_the_latest_incident(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("run", "--workspace", str(workspace), "--fault", "policy_modified", "--incident", "INC-T4") == cli.EXIT_OK
    capsys.readouterr()
    assert run_cli("report", "--workspace", str(workspace)) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "incident    : INC-T4" in out
    assert "sha256      :" in out


def test_report_json_matches_the_file(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("run", "--workspace", str(workspace), "--fault", "state_corrupted", "--incident", "INC-T5") == cli.EXIT_OK
    capsys.readouterr()
    assert run_cli("report", "--workspace", str(workspace), "--incident", "INC-T5", "--json") == cli.EXIT_OK
    printed = json.loads(capsys.readouterr().out)
    stored = json.loads((workspace / ".immune" / "incidents" / "INC-T5.json").read_text(encoding="utf-8"))
    assert printed == stored
    assert printed["run_id"] == "INC-T5"


def test_report_for_an_unknown_incident_is_a_usage_error(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (workspace / ".immune" / "incidents").mkdir(parents=True, exist_ok=True)
    assert run_cli("report", "--workspace", str(workspace), "--incident", "INC-NOPE") == cli.EXIT_USAGE
    assert "INC-NOPE" in capsys.readouterr().err


# -- test matrix ------------------------------------------------------------
def test_test_runs_a_single_scenario(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("test", "--workspace", str(workspace), "--scenario", "F01") == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "F01 PASSED" in out
    assert "result      : 1/1 passed" in out


def test_test_rejects_an_unknown_scenario(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("test", "--workspace", str(workspace), "--scenario", "F99") == cli.EXIT_USAGE
    assert "unknown scenario F99" in capsys.readouterr().err


def test_test_rejects_a_mixed_scenario_list(workspace: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli("test", "--workspace", str(workspace), "--scenario", "F01", "--scenario", "F99") == cli.EXIT_USAGE
    assert "F99" in capsys.readouterr().err
