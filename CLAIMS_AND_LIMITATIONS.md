# Claims and Limitations

**Original Project Concept, Architecture & Direction:** **ALY HUSSEIN ZOPAIR — علي حسين زبير**

Every claim this branch supports is listed with the scenario that produced its
evidence, the file a reader can inspect, the verification result and the environment it
was tested in. A claim without a row here is not supported.

**Status vocabulary:** VERIFIED (executed, evidence verified), PARTIALLY VERIFIED
(executed with a stated gap), NOT EXECUTED (no result), UNSUPPORTED (not available in
this environment, or refused by design).

## 1. Claims table

| # | Claim | Scenario | Evidence file | Verification | Tested environment | Limitations | Status |
|---|---|---|---|---|---|---|---|
| 1 | The tool detects a monitored process stopping | H02 | `incident-records.json`, `raw-events.jsonl` | verified 21/21 | container | synthetic agent only | VERIFIED |
| 2 | The tool detects a stalled heartbeat while the process is alive | H03 | `incident-records.json`, `heartbeat-records.json` | verified 21/21 | container | threshold-dependent | VERIFIED |
| 3 | The tool detects modification, deletion and corruption of a monitored file | H04, H05, H06 | `incident-records.json` | verified 21/21 | container | files it was configured to watch | VERIFIED |
| 4 | Evidence is written before repair and the chain detects later tampering | H14, `tests/test_evidence_verifier.py` | `raw-events.jsonl`, `verification-report.json` | verified 21/21 | container | hash chain is not a signature | VERIFIED |
| 5 | Restore reproduces the baseline bytes exactly | H07 | `incident-records.json` (hashes), `raw-events.jsonl` | verified 21/21 | container | only from a verified clean copy | VERIFIED |
| 6 | A corrupted restore source is refused instead of used | H13 | `incident-records.json`, `raw-events.jsonl` | verified 21/21 | container | — | VERIFIED |
| 7 | The process is restarted and a new identity is proven | H08, H09 | `process-identities.json`, `recovery-records.json` | verified 21/21 | container | pid + start time + boot id + run id | VERIFIED |
| 8 | The heartbeat advances after recovery | H10 | `heartbeat-records.json` | verified 21/21 | container | 80 ms observation window | VERIFIED |
| 9 | A started process with a failing health check is a failed recovery | H11 | `recovery-records.json` | verified 21/21 | container | — | VERIFIED |
| 10 | Restart loops are bounded and refused at the ceiling | H12 | `incident-records.json`, `recovery-records.json` | verified 21/21 | container | ceiling is configuration | VERIFIED |
| 11 | A process outside the test scope is untouched | H15 | `raw-events.jsonl`, `incident-records.json` | verified 21/21 | container | one bystander per trial | VERIFIED |
| 12 | Cleanup leaves no process behind | H16, all trials | `metrics.json` (`cleanup_failures: 0`) | verified 21/21 | container | same user only | VERIFIED |
| 13 | A clean run produces no false alarm | H01, H17 | `metrics.json` (`false_alarms: 0`) | verified 21/21 | container | 40 clean trials | VERIFIED |
| 14 | Repeated incidents each get their own id and evidence | H18 | `incident-records.json` | verified 21/21 | container | three incidents per trial | VERIFIED |
| 15 | A missing capability is recorded and the tool fails closed | H19 | `environment.json`, `raw-events.jsonl` | verified 21/21 | container | `CapEff=0` here | VERIFIED |
| 16 | Resource limits bound the managed process | H20 | `incident-records.json`, `metrics.json` | verified 21/21 | container | `RLIMIT_AS` only | VERIFIED |
| 17 | Reports are internally consistent and an independent verifier confirms them | all bundles | `verification-report.json` | verified 21/21 ×4 | container | consistency, not authenticity | VERIFIED |
| 18 | The verifier rejects corrupted evidence | `tests/test_evidence_verifier.py` | test run | 12/12 tests pass | container | six corruption classes | VERIFIED |
| 19 | The immunity cycle costs about 0.4 s and detects in under 2 ms | H21, all fault trials | `metrics.json` | verified 21/21 | container, 1 CPU | not representative of a host | PARTIALLY VERIFIED |
| 20 | The tool works on a real Linux host | — | — | — | none | host campaign NOT EXECUTED | NOT EXECUTED |
| 21 | systemd integration, boot autostart | — | — | — | none | not implemented; no systemd here | NOT EXECUTED |
| 22 | Kernel-level protection (IMA/EVM, eBPF) | — | — | — | none | not implemented | UNSUPPORTED |
| 23 | Protection against an attacker holding the same Unix account | — | — | — | none | baseline, clean copy and evidence are writable by that account | UNSUPPORTED |
| 24 | Host-wide process control or observation of other users' processes | H19 (fail-closed only) | `environment.json` | verified 21/21 | container | `CapEff=0`, no ptrace | UNSUPPORTED |
| 25 | Long-duration stability (hours) | — | — | — | none | only short cycles measured | NOT EXECUTED |

## 2. Limitations

1. **Synthetic subject.** The managed process is written for this PoC. No third-party
   or production service has ever been supervised.
2. **Container only.** Every executed result is a container result. The host campaign
   is NOT EXECUTED; see [LINUX_HOST_RESULTS.md](LINUX_HOST_RESULTS.md).
3. **Same-account attacker.** The baseline, clean copy and evidence vault are files the
   running account can write. Tampering is detected relative to a trusted reference; it
   is not prevented.
4. **Hash chain, not a signature.** The manifest and chain detect edits; they do not
   authenticate the producer.
5. **Self-authored expectations.** The same author wrote the scenarios, the code and the
   expectations. The independent verifier checks consistency, not correctness of the
   expectations.
6. **Short windows.** Observation windows are 80 ms and cycles are sub-second. Nothing
   here measures hours of operation.
7. **One process per workspace.** Multi-process supervision is not implemented.
8. **No privileged observation.** `CapEff=0`, so other users' processes are invisible
   and untestable; the tool records that and refuses to pretend otherwise.
9. **Latency is indicative.** One shared CPU. No comparison with other tools was made,
   and none is claimed.

## 3. Wording rules applied in this repository

Not used anywhere: "complete immunity", "absolute protection", "guaranteed
self-healing", "protects all Linux systems", "prevents all attacks", "host-level
protection". Where a stronger claim might be tempting, the text names the test that
would be needed instead.
