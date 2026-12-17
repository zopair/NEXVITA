# Threat Model

**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

## 1. What the tool defends against

| Threat | Mechanism | Tested by |
|---|---|---|
| A monitored file is modified, deleted or corrupted while the process runs | baseline hash comparison, evidence before repair, verified restore | H04, H05, H06, H07 |
| The managed process dies unexpectedly | identity check, process state read, restart under a guard | H02, H08 |
| The process is alive but wedged | heartbeat freshness, sequence advance, stall threshold | H03 |
| The restarted process is not actually healthy | post-restart health observation and an independent health check | H10, H11 |
| A restart storm | attempt ceiling, bounded backoff, refusal recorded | H12 |
| The clean copy was damaged | clean-copy verification before any restore | H13 |
| Someone edits the evidence log | hash chain, refusal to trust or restart on a broken chain | H14 |
| The tool kills the wrong process | identity = pid + start time + boot id + run id, re-verified immediately before each signal, pidfd where available | H09, H15, `tests/test_runtime_tool_fixes.py` |
| A report claims more than its evidence shows | an independent verifier that cross-checks reports against raw events | all bundles, `tests/test_evidence_verifier.py` |

## 2. What the tool does not defend against

| Threat | Why not | Status |
|---|---|---|
| An attacker who already holds the same Unix account | the baseline, clean copy and evidence are writable by that account; the attacker can rewrite data and hashes together | UNSUPPORTED |
| An attacker with root or a privileged container | nothing here is privileged; a privileged attacker can do anything the tool can and more | UNSUPPORTED |
| Kernel-level tampering (modules, eBPF, IMA bypass) | no kernel integrity monitoring is implemented | UNSUPPORTED |
| Other users' processes | `CapEff=0`; no ptrace, no visibility | UNSUPPORTED |
| Network attacks | the tool opens no port and makes no network call | out of scope |
| Supply-chain compromise of Python or the OS | out of scope for this PoC | out of scope |
| Denial of service against the workspace filesystem | not modelled | NOT EXECUTED |

## 3. Trust boundaries

1. **The workspace** is the only place the tool writes. Everything inside it is
   assumed writable by the same account, and that assumption is the reason the
   same-account threat is out of scope.
2. **The recorded identity** is trusted because it is captured from `/proc` at start
   time and re-read at signal time. It is not trusted across a reboot (the boot id
   changes).
3. **The clean copy** is trusted only after its hash matches the sealed manifest.
4. **The evidence chain** is trusted as internally consistent. It is not trusted as
   authentic.
5. **The verifier** is trusted because it is a separate package with its own
   implementation; a test asserts it does not import the execution package.

## 4. Assumptions

- `/proc` reports process start time and boot id consistently for the life of a process.
- `os.replace` is atomic on the workspace filesystem.
- The clock is monotonic enough over a sub-second cycle for the recorded timings.
- No other process writes into the trial workspace.
- The account running the tool is the account that owns the managed process.

Each assumption is listed in the run report's `untested_assumptions` section so a
reader can challenge it.
