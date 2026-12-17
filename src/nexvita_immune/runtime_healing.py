"""Verified self-healing restore for the runtime self-healing PoC.

Restore writes the clean copy over the damaged file through a temporary file in
the same directory and an atomic ``os.replace``. Every path is resolved inside
the declared scope first, symlinks are refused at every component, the clean
copy is re-hashed before it is used, and the restored file is re-hashed and
re-checked for its permission bits afterwards.

A restore is only reported as successful when every requested file passed that
final verification. A partial or unverifiable restore reports failure.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import stat
import tempfile
import time
from typing import Iterable

from .runtime_baseline import (
    GoldenBaseline,
    RuntimeIntegrityError,
    ScopePathError,
    hash_regular_file,
    resolve_scope_path,
)

TEMP_PREFIX = ".immune-restore-"


@dataclass(frozen=True)
class RestoredFile:
    """Per-file restore outcome."""

    relative_path: str
    expected_sha256: str
    restored_sha256: str | None
    expected_permissions: int
    restored_permissions: int | None
    verified: bool
    atomic_replace_used: bool
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "relative_path": self.relative_path,
            "expected_sha256": self.expected_sha256,
            "restored_sha256": self.restored_sha256,
            "expected_permissions": self.expected_permissions,
            "restored_permissions": self.restored_permissions,
            "verified": self.verified,
            "atomic_replace_used": self.atomic_replace_used,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class RecoveryResult:
    """Aggregate restore outcome for one incident."""

    attempted: bool
    restored: tuple[RestoredFile, ...]
    failure_reason: str | None
    verification_passed: bool
    duration_ms: float

    def to_dict(self) -> dict:
        return {
            "attempted": self.attempted,
            "verification_passed": self.verification_passed,
            "failure_reason": self.failure_reason,
            "duration_ms": round(self.duration_ms, 3),
            "restored": [item.to_dict() for item in self.restored],
        }


def _read_clean_copy(path: Path) -> bytes:
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise RuntimeIntegrityError(f"clean copy cannot be opened: {exc.strerror}") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise RuntimeIntegrityError("clean copy is not a regular file")
        with os.fdopen(fd, "rb", closefd=False) as handle:
            return handle.read()
    finally:
        os.close(fd)


def _ensure_parent_directory(scope_root: Path, target: Path) -> Path:
    """Create missing parent directories, refusing any symlinked component."""
    parent = target.parent
    scope_real = os.path.realpath(scope_root)
    relative = os.path.relpath(parent, scope_real)
    if relative == ".":
        return parent
    current = Path(scope_real)
    for part in relative.split(os.sep):
        current = current / part
        if current.is_symlink():
            raise ScopePathError(f"symlink component rejected: {current}")
        if not current.exists():
            current.mkdir()
        elif not current.is_dir():
            raise RuntimeIntegrityError(f"restore parent is not a directory: {current}")
    resolved = os.path.realpath(parent)
    if os.path.commonpath([scope_real, resolved]) != scope_real:
        raise ScopePathError("restore parent escapes the declared scope")
    return parent


def restore_from_clean_copy(
    baseline: GoldenBaseline, relative_paths: Iterable[str]
) -> RecoveryResult:
    """Restore the listed files from the golden clean copy and verify them."""
    baseline.verify_manifest()
    scope = Path(baseline.scope_root)
    requested = list(relative_paths)
    started = time.perf_counter()

    if not requested:
        return RecoveryResult(
            attempted=False,
            restored=(),
            failure_reason="no files were requested for restore",
            verification_passed=False,
            duration_ms=(time.perf_counter() - started) * 1000.0,
        )

    outcomes: list[RestoredFile] = []
    failures: list[str] = []

    for relative_path in requested:
        entry = baseline.require_entry(relative_path)
        try:
            # A symlink is allowed only at the final component, and only so that
            # the atomic rename below replaces the link instead of writing
            # through it. Nothing here opens the link target.
            target = resolve_scope_path(
                scope, relative_path, allow_final_symlink=True
            )
            target_was_symlink = os.path.islink(target)
            clean_copy = baseline.clean_copy_path(relative_path)
        except RuntimeIntegrityError as exc:
            failures.append(f"{relative_path}: {exc}")
            outcomes.append(
                RestoredFile(
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    restored_sha256=None,
                    expected_permissions=entry.permissions,
                    restored_permissions=None,
                    verified=False,
                    atomic_replace_used=False,
                    detail=f"unsafe target: {exc}",
                )
            )
            continue

        if not clean_copy.is_file():
            failures.append(f"{relative_path}: clean copy is missing")
            outcomes.append(
                RestoredFile(
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    restored_sha256=None,
                    expected_permissions=entry.permissions,
                    restored_permissions=None,
                    verified=False,
                    atomic_replace_used=False,
                    detail="clean copy is missing",
                )
            )
            continue

        try:
            data = _read_clean_copy(clean_copy)
        except RuntimeIntegrityError as exc:
            failures.append(f"{relative_path}: {exc}")
            outcomes.append(
                RestoredFile(
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    restored_sha256=None,
                    expected_permissions=entry.permissions,
                    restored_permissions=None,
                    verified=False,
                    atomic_replace_used=False,
                    detail=f"clean copy unreadable: {exc}",
                )
            )
            continue

        if sha256(data).hexdigest() != entry.sha256 or len(data) != entry.size_bytes:
            failures.append(f"{relative_path}: clean copy does not match the baseline")
            outcomes.append(
                RestoredFile(
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    restored_sha256=sha256(data).hexdigest(),
                    expected_permissions=entry.permissions,
                    restored_permissions=None,
                    verified=False,
                    atomic_replace_used=False,
                    detail="clean copy failed its integrity check; nothing was written",
                )
            )
            continue

        temp_path: str | None = None
        try:
            parent = _ensure_parent_directory(scope, target)
            handle, temp_path = tempfile.mkstemp(
                dir=str(parent), prefix=TEMP_PREFIX, suffix=".tmp"
            )
            with os.fdopen(handle, "wb") as temp_handle:
                temp_handle.write(data)
                temp_handle.flush()
                os.fsync(temp_handle.fileno())
            os.chmod(temp_path, entry.permissions)
            os.replace(temp_path, target)
            temp_path = None
        except (OSError, RuntimeIntegrityError) as exc:
            failures.append(f"{relative_path}: restore failed: {exc}")
            outcomes.append(
                RestoredFile(
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    restored_sha256=None,
                    expected_permissions=entry.permissions,
                    restored_permissions=None,
                    verified=False,
                    atomic_replace_used=False,
                    detail=f"restore failed: {exc}",
                )
            )
            continue
        finally:
            if temp_path is not None and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass

        # Verification is a fresh read of the restored path, not the bytes we held.
        try:
            restored_digest, restored_size = hash_regular_file(target)
            restored_permissions = stat.S_IMODE(
                os.stat(target, follow_symlinks=False).st_mode
            )
        except (OSError, RuntimeIntegrityError) as exc:
            failures.append(f"{relative_path}: post-restore read failed: {exc}")
            outcomes.append(
                RestoredFile(
                    relative_path=relative_path,
                    expected_sha256=entry.sha256,
                    restored_sha256=None,
                    expected_permissions=entry.permissions,
                    restored_permissions=None,
                    verified=False,
                    atomic_replace_used=True,
                    detail=f"post-restore read failed: {exc}",
                )
            )
            continue

        verified = (
            restored_digest == entry.sha256
            and restored_size == entry.size_bytes
            and restored_permissions == entry.permissions
        )
        if not verified:
            failures.append(f"{relative_path}: post-restore verification failed")
        if target_was_symlink:
            detail = "replaced a symlink at the target path; the link was never followed"
        elif verified:
            detail = ""
        else:
            detail = "digest or permission mismatch after restore"
        outcomes.append(
            RestoredFile(
                relative_path=relative_path,
                expected_sha256=entry.sha256,
                restored_sha256=restored_digest,
                expected_permissions=entry.permissions,
                restored_permissions=restored_permissions,
                verified=verified,
                atomic_replace_used=True,
                detail=detail,
            )
        )

    verification_passed = bool(outcomes) and all(item.verified for item in outcomes)
    failure_reason = "; ".join(failures) if failures else None
    if not verification_passed and failure_reason is None:
        failure_reason = "post-restore verification did not pass"
    return RecoveryResult(
        attempted=True,
        restored=tuple(outcomes),
        failure_reason=failure_reason,
        verification_passed=verification_passed,
        duration_ms=(time.perf_counter() - started) * 1000.0,
    )
