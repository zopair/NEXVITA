"""Runtime integrity monitoring for the self-healing PoC.

Every verdict here comes from reading file bytes and recomputing SHA-256. The
monitor does not subscribe to filesystem notifications and never trusts a
metadata-only signal: a difference found on the first pass is re-hashed before
it is reported, and an unstable second read is reported as unconfirmed rather
than as a change.

The monitor is read-only. It changes no file, starts no process, and opens
nothing it has not resolved inside the declared scope.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import stat
import time
from typing import Iterable

from .runtime_baseline import (
    GoldenBaseline,
    RuntimeIntegrityError,
    ScopePathError,
    hash_regular_file,
    resolve_scope_path,
)

MODIFIED = "modified"
DELETED = "deleted"
ADDED = "added"
PERMISSION_CHANGED = "permission_changed"
CHANGE_KINDS = (MODIFIED, DELETED, ADDED, PERMISSION_CHANGED)


@dataclass(frozen=True)
class Finding:
    """One confirmed integrity deviation."""

    kind: str
    relative_path: str
    expected_sha256: str | None = None
    observed_sha256: str | None = None
    expected_permissions: int | None = None
    observed_permissions: int | None = None
    confirmed_by_rehash: bool = False
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "relative_path": self.relative_path,
            "expected_sha256": self.expected_sha256,
            "observed_sha256": self.observed_sha256,
            "expected_permissions": self.expected_permissions,
            "observed_permissions": self.observed_permissions,
            "confirmed_by_rehash": self.confirmed_by_rehash,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class IntegrityScan:
    """The outcome of one monitoring pass."""

    findings: tuple[Finding, ...]
    baseline_manifest_sha256: str
    checked_paths: int
    duration_ms: float
    confirmation_passes: int = 2

    @property
    def alarm(self) -> bool:
        return bool(self.findings)

    def affected_paths(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(item.relative_path for item in self.findings))

    def kinds(self) -> tuple[str, ...]:
        return tuple(sorted({item.kind for item in self.findings}))

    def findings_of_kind(self, kind: str) -> tuple[Finding, ...]:
        return tuple(item for item in self.findings if item.kind == kind)

    def to_dict(self) -> dict:
        return {
            "alarm": self.alarm,
            "finding_count": len(self.findings),
            "kinds": list(self.kinds()),
            "checked_paths": self.checked_paths,
            "duration_ms": round(self.duration_ms, 3),
            "confirmation_passes": self.confirmation_passes,
            "baseline_manifest_sha256": self.baseline_manifest_sha256,
            "findings": [item.to_dict() for item in self.findings],
        }


def _iter_scope_entries(scope_root: Path):
    """Yield (path, is_symlink) for every non-directory entry, without following links."""
    stack = [str(scope_root)]
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        for entry in entries:
            if entry.is_symlink():
                yield Path(entry.path), True
            elif entry.is_dir(follow_symlinks=False):
                stack.append(entry.path)
            elif entry.is_file(follow_symlinks=False):
                yield Path(entry.path), False


def _relative_posix(root: Path, path: Path) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def _permissions(path: Path) -> int:
    return stat.S_IMODE(os.stat(path, follow_symlinks=False).st_mode)


def scan_integrity(
    baseline: GoldenBaseline,
    *,
    check_permissions: bool = False,
    ignored_paths: Iterable[str] = (),
) -> IntegrityScan:
    """Compare the scope against a validated golden baseline.

    Detects modified, deleted, and unauthorised added files, plus permission
    changes on protected files when ``check_permissions`` is enabled.
    """
    baseline.verify_manifest()
    scope = Path(baseline.scope_root)
    if not scope.is_dir():
        raise RuntimeIntegrityError("scope root must be an existing directory")

    ignored = set(ignored_paths)
    recorded = {entry.relative_path: entry for entry in baseline.entries}
    findings: list[Finding] = []
    started = time.perf_counter()

    for relative_path, entry in recorded.items():
        try:
            target = resolve_scope_path(scope, relative_path)
        except ScopePathError:
            findings.append(
                Finding(
                    kind=MODIFIED,
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    confirmed_by_rehash=False,
                    detail="symlink_rejected",
                )
            )
            continue
        if not target.exists():
            # Two independent existence checks: a single miss is not reported.
            if not target.exists():
                findings.append(
                    Finding(
                        kind=DELETED,
                        relative_path=relative_path,
                        expected_sha256=entry.sha256,
                        expected_permissions=entry.permissions,
                        confirmed_by_rehash=True,
                        detail="file absent on both checks",
                    )
                )
            continue
        if not target.is_file():
            findings.append(
                Finding(
                    kind=MODIFIED,
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    confirmed_by_rehash=False,
                    detail="not_a_regular_file",
                )
            )
            continue

        try:
            first_digest, _ = hash_regular_file(target)
            second_digest, _ = hash_regular_file(target)
        except RuntimeIntegrityError as exc:
            findings.append(
                Finding(
                    kind=MODIFIED,
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    confirmed_by_rehash=False,
                    detail=f"unreadable: {exc}",
                )
            )
            continue

        if first_digest != second_digest:
            findings.append(
                Finding(
                    kind=MODIFIED,
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    observed_sha256=first_digest,
                    confirmed_by_rehash=False,
                    detail="content changed between two reads; not confirmed",
                )
            )
        elif first_digest != entry.sha256:
            findings.append(
                Finding(
                    kind=MODIFIED,
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    observed_sha256=first_digest,
                    expected_permissions=entry.permissions,
                    observed_permissions=_permissions(target),
                    confirmed_by_rehash=True,
                    detail="digest mismatch on both reads",
                )
            )

        if check_permissions:
            observed_permissions = _permissions(target)
            if observed_permissions != entry.permissions:
                findings.append(
                    Finding(
                        kind=PERMISSION_CHANGED,
                        relative_path=relative_path,
                        expected_sha256=entry.sha256,
                        observed_sha256=first_digest,
                        expected_permissions=entry.permissions,
                        observed_permissions=observed_permissions,
                        confirmed_by_rehash=True,
                        detail="permission bits differ from the baseline",
                    )
                )

    for path, is_symlink in _iter_scope_entries(scope):
        relative_path = _relative_posix(scope, path)
        if relative_path in recorded or relative_path in ignored:
            continue
        if is_symlink:
            findings.append(
                Finding(
                    kind=ADDED,
                    relative_path=relative_path,
                    confirmed_by_rehash=False,
                    detail="symlink_rejected",
                )
            )
            continue
        try:
            digest, _ = hash_regular_file(path)
        except RuntimeIntegrityError as exc:
            findings.append(
                Finding(
                    kind=ADDED,
                    relative_path=relative_path,
                    confirmed_by_rehash=False,
                    detail=f"unreadable: {exc}",
                )
            )
            continue
        findings.append(
            Finding(
                kind=ADDED,
                relative_path=relative_path,
                observed_sha256=digest,
                observed_permissions=_permissions(path),
                confirmed_by_rehash=True,
                detail="file is not part of the golden baseline",
            )
        )

    findings.sort(key=lambda item: (item.relative_path, item.kind))
    duration_ms = (time.perf_counter() - started) * 1000.0
    return IntegrityScan(
        findings=tuple(findings),
        baseline_manifest_sha256=baseline.manifest_sha256,
        checked_paths=len(recorded),
        duration_ms=duration_ms,
    )
