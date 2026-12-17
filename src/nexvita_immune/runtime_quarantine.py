"""Evidence-preserving quarantine for the runtime self-healing PoC.

Quarantine here means one thing: take a byte-exact copy of the infected file,
store it under a content digest, and record the capture in an append-only log.
Nothing in this module executes, imports, unpacks, or repairs the captured
bytes, and the stored evidence is written read-only and never overwritten.

The vault is a local directory. Its log is hash-chained, which makes an
accidental edit or a naive truncation visible; it is not a signature, and it
does not stop an attacker who owns the account from rewriting the log and the
evidence together.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
from typing import Any, Iterable

from .provenance import canonical_json_bytes
from .runtime_baseline import RuntimeIntegrityError, hash_regular_file

QUARANTINE_SCHEMA_VERSION = "1.0"
LOG_FILENAME = "evidence_log.jsonl"
EVIDENCE_MODE = 0o400
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_RECORD_FIELDS = {
    "schema_version",
    "incident_id",
    "evidence_id",
    "relative_path",
    "evidence_file",
    "evidence_sha256",
    "evidence_size_bytes",
    "observed_sha256",
    "expected_sha256",
    "captured_at_utc",
    "sequence",
    "previous_record_sha256",
    "record_sha256",
}


class QuarantineError(RuntimeIntegrityError):
    """Raised when evidence cannot be captured or the vault cannot be trusted."""


@dataclass(frozen=True)
class QuarantineRecord:
    """One captured piece of evidence."""

    incident_id: str
    evidence_id: str
    relative_path: str
    evidence_file: str
    evidence_sha256: str
    evidence_size_bytes: int
    observed_sha256: str | None
    expected_sha256: str | None
    captured_at_utc: str
    sequence: int
    previous_record_sha256: str | None
    record_sha256: str
    schema_version: str = QUARANTINE_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "incident_id": self.incident_id,
            "evidence_id": self.evidence_id,
            "relative_path": self.relative_path,
            "evidence_file": self.evidence_file,
            "evidence_sha256": self.evidence_sha256,
            "evidence_size_bytes": self.evidence_size_bytes,
            "observed_sha256": self.observed_sha256,
            "expected_sha256": self.expected_sha256,
            "captured_at_utc": self.captured_at_utc,
            "sequence": self.sequence,
            "previous_record_sha256": self.previous_record_sha256,
            "record_sha256": self.record_sha256,
        }

    @staticmethod
    def payload(record: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in record.items() if key != "record_sha256"}

    @classmethod
    def digest(cls, record: dict[str, Any]) -> str:
        return sha256(canonical_json_bytes(cls.payload(record))).hexdigest()


def _require_safe_id(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _SAFE_ID.match(value):
        raise QuarantineError(
            f"{field} must be a short identifier of letters, digits, '.', '_' or '-'"
        )
    return value


def _stamp(moment: str | None) -> str:
    return moment or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class QuarantineVault:
    """Append-only evidence store for one incident family."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._log_path = self.root / LOG_FILENAME

    @property
    def log_path(self) -> Path:
        return self._log_path

    # -- reading ---------------------------------------------------------
    def records(self) -> tuple[QuarantineRecord, ...]:
        if not self._log_path.exists():
            return ()
        rows: list[QuarantineRecord] = []
        for line in self._log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except ValueError as exc:
                raise QuarantineError("evidence log contains invalid JSON") from exc
            if not isinstance(raw, dict) or set(raw) != _RECORD_FIELDS:
                raise QuarantineError("evidence log record has unexpected fields")
            rows.append(QuarantineRecord(**raw))
        return tuple(rows)

    def verify_chain(self) -> bool:
        """Verify record digests, chain links, and stored evidence digests."""
        previous: str | None = None
        for expected_sequence, record in enumerate(self.records(), start=1):
            if record.sequence != expected_sequence:
                raise QuarantineError("evidence log sequence is not contiguous")
            if record.previous_record_sha256 != previous:
                raise QuarantineError("evidence log chain link is broken")
            if QuarantineRecord.digest(record.to_dict()) != record.record_sha256:
                raise QuarantineError("evidence log record digest does not match")
            evidence_path = self.root / record.evidence_file
            if not evidence_path.is_file():
                raise QuarantineError("stored evidence file is missing")
            digest, size = hash_regular_file(evidence_path)
            if digest != record.evidence_sha256 or size != record.evidence_size_bytes:
                raise QuarantineError("stored evidence no longer matches its record")
            previous = record.record_sha256
        return True

    def records_for(self, incident_id: str) -> tuple[QuarantineRecord, ...]:
        return tuple(item for item in self.records() if item.incident_id == incident_id)

    def evidence_path(self, record: QuarantineRecord) -> Path:
        return self.root / record.evidence_file

    # -- writing ---------------------------------------------------------
    def quarantine(
        self,
        *,
        incident_id: str,
        relative_path: str,
        source_path: str | Path,
        observed_sha256: str | None,
        expected_sha256: str | None,
        captured_at_utc: str | None = None,
    ) -> QuarantineRecord:
        """Copy the infected file into the vault without overwriting evidence."""
        _require_safe_id(incident_id, "incident_id")
        if not isinstance(relative_path, str) or not relative_path:
            raise QuarantineError("relative_path must be a non-empty string")

        source = Path(source_path)
        flags = os.O_RDONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            source_fd = os.open(str(source), flags)
        except OSError as exc:
            raise QuarantineError(f"cannot open the infected file: {exc.strerror}") from exc
        try:
            info = os.fstat(source_fd)
            if not stat.S_ISREG(info.st_mode):
                raise QuarantineError("only a regular file can be quarantined")
            data = b""
            with os.fdopen(source_fd, "rb", closefd=False) as handle:
                data = handle.read()
        finally:
            os.close(source_fd)

        observed_digest = sha256(data).hexdigest()
        if observed_sha256 is not None and observed_digest != observed_sha256:
            raise QuarantineError(
                "the file changed between detection and quarantine; evidence not stored"
            )

        existing = self.records()
        sequence = len(existing) + 1
        previous = existing[-1].record_sha256 if existing else None
        incident_dir = self.root / incident_id
        incident_dir.mkdir(parents=True, exist_ok=True)
        basename = os.path.basename(relative_path) or "evidence"
        evidence_name = f"{sequence:03d}-{basename}.evidence"
        evidence_path = incident_dir / evidence_name
        relative_evidence = f"{incident_id}/{evidence_name}"

        write_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        try:
            evidence_fd = os.open(str(evidence_path), write_flags, EVIDENCE_MODE)
        except FileExistsError as exc:
            raise QuarantineError("refusing to overwrite existing evidence") from exc
        try:
            with os.fdopen(evidence_fd, "wb", closefd=False) as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
        finally:
            os.close(evidence_fd)
        os.chmod(evidence_path, EVIDENCE_MODE)

        stored_digest, stored_size = hash_regular_file(evidence_path)
        if stored_digest != observed_digest:
            evidence_path.unlink(missing_ok=True)
            raise QuarantineError("stored evidence does not match the captured bytes")

        record_payload = {
            "schema_version": QUARANTINE_SCHEMA_VERSION,
            "incident_id": incident_id,
            "evidence_id": f"{incident_id}-ev{sequence:03d}",
            "relative_path": relative_path,
            "evidence_file": relative_evidence,
            "evidence_sha256": stored_digest,
            "evidence_size_bytes": stored_size,
            "observed_sha256": observed_sha256 or observed_digest,
            "expected_sha256": expected_sha256,
            "captured_at_utc": _stamp(captured_at_utc),
            "sequence": sequence,
            "previous_record_sha256": previous,
        }
        record = QuarantineRecord(
            **record_payload, record_sha256=QuarantineRecord.digest(record_payload)
        )
        self._append(record)
        return record

    def _append(self, record: QuarantineRecord) -> None:
        try:
            line = json.dumps(
                record.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
            )
        except (TypeError, ValueError) as exc:  # pragma: no cover - defensive
            raise QuarantineError(str(exc)) from exc
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
        fd = os.open(str(self._log_path), flags, 0o600)
        try:
            with os.fdopen(fd, "ab", closefd=False) as handle:
                handle.write((line + "\n").encode("utf-8"))
                handle.flush()
                os.fsync(handle.fileno())
        finally:
            os.close(fd)


def quarantine_findings(
    vault: QuarantineVault,
    *,
    incident_id: str,
    scope_root: str | Path,
    findings: Iterable[Any],
    captured_at_utc: str | None = None,
) -> tuple[QuarantineRecord, ...]:
    """Capture evidence for every finding whose file still exists on disk."""
    from .runtime_baseline import resolve_scope_path

    records: list[QuarantineRecord] = []
    for finding in findings:
        if finding.kind not in {"modified", "added", "permission_changed"}:
            continue
        try:
            target = resolve_scope_path(scope_root, finding.relative_path)
        except RuntimeIntegrityError:
            continue
        if not target.is_file():
            continue
        records.append(
            vault.quarantine(
                incident_id=incident_id,
                relative_path=finding.relative_path,
                source_path=target,
                observed_sha256=finding.observed_sha256,
                expected_sha256=finding.expected_sha256,
                captured_at_utc=captured_at_utc,
            )
        )
    return tuple(records)


__all__ = [
    "EVIDENCE_MODE",
    "QuarantineError",
    "QuarantineRecord",
    "QuarantineVault",
    "quarantine_findings",
]
