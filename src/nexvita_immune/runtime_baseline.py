"""Golden-baseline integrity manifests for the runtime self-healing PoC.

The module is standard-library only. It records the SHA-256 digest, byte size,
and permission bits of an explicit list of files inside one declared scope
root, and keeps an independent clean copy of each recorded file.

Scope of trust: a hash recorded here establishes content integrity against
accidental or unsophisticated change. It does not authenticate the writer. An
attacker who controls the same account can rewrite the protected file, the
manifest, and the clean copy together, and SHA-256 will happily agree with the
forged state. Read-only filesystem mode is likewise a speed bump, not a
boundary. See ``docs/DIGITAL_RESILIENCE_LAB_SPEC.md`` section 13.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from typing import Any, Iterable

from .provenance import ProvenanceError, canonical_json_bytes

BASELINE_SCHEMA_VERSION = "1.0"
CLEAN_COPY_SUBDIR = "files"
_HEX_64 = re.compile(r"^[0-9a-f]{64}$")
_MAX_PERMISSION_BITS = 0o7777


class RuntimeIntegrityError(ValueError):
    """Raised when a baseline, path, or restore target breaks the safety contract."""


class ScopePathError(RuntimeIntegrityError):
    """Raised when a path escapes the declared scope or resolves through a symlink."""


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RuntimeIntegrityError(f"{field} must be a non-empty string")
    return value


def _require_int(value: Any, field: str, minimum: int, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RuntimeIntegrityError(f"{field} must be an integer")
    if value < minimum or (maximum is not None and value > maximum):
        raise RuntimeIntegrityError(f"{field} is outside the permitted range")
    return value


def _split_relative_path(relative_path: Any) -> tuple[str, ...]:
    """Split and validate a scope-relative path without touching the filesystem."""
    if not isinstance(relative_path, str) or not relative_path:
        raise ScopePathError("relative_path must be a non-empty string")
    if "\x00" in relative_path:
        raise ScopePathError("relative_path must not contain NUL bytes")
    if relative_path.startswith(("/", "\\")):
        raise ScopePathError("absolute paths are outside the declared scope")
    if PurePosixPath(relative_path).is_absolute():
        raise ScopePathError("absolute paths are outside the declared scope")
    parts = relative_path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ScopePathError(
            "relative_path must not contain empty, '.' or '..' segments"
        )
    return tuple(parts)


def _safe_join(
    root_real: str, relative_path: str, *, allow_final_symlink: bool = False
) -> Path:
    """Join a validated relative path under an already-resolved root.

    A symlink in any component is rejected. ``allow_final_symlink`` exists for
    the restore path only: it lets the caller replace a symlink at the target
    with an atomic rename, which never writes through the link. It never lets a
    read or a write follow the link.
    """
    parts = _split_relative_path(relative_path)
    current = Path(root_real)
    last_index = len(parts) - 1
    for index, part in enumerate(parts):
        current = current / part
        if current.is_symlink():
            if not (allow_final_symlink and index == last_index):
                raise ScopePathError(f"symlink component rejected: {relative_path}")
            parent_real = os.path.realpath(current.parent)
            if os.path.commonpath([root_real, parent_real]) != root_real:
                raise ScopePathError("symlink parent escapes the declared scope")
            return current
    resolved = os.path.realpath(current)
    try:
        contained = os.path.commonpath([root_real, resolved]) == root_real
    except ValueError as exc:  # mixed absolute/relative, cannot happen by construction
        raise ScopePathError("path containment could not be established") from exc
    if not contained:
        raise ScopePathError("resolved path escapes the declared scope")
    return current


def resolve_scope_path(
    scope_root: str | Path,
    relative_path: str,
    *,
    require_regular_file: bool = False,
    allow_final_symlink: bool = False,
) -> Path:
    """Resolve one relative path inside a scope root, rejecting escapes.

    Rejects absolute paths, empty/'.'/'..' segments, NUL bytes, and any path
    component that is a symlink (including a dangling one). The resolved path
    must stay inside the scope root.
    """
    root = Path(scope_root)
    if not root.is_dir():
        raise RuntimeIntegrityError("scope root must be an existing directory")
    target = _safe_join(
        os.path.realpath(root), relative_path, allow_final_symlink=allow_final_symlink
    )
    if require_regular_file:
        if not target.exists():
            raise RuntimeIntegrityError(f"file is missing inside the scope: {relative_path}")
        if not target.is_file():
            raise RuntimeIntegrityError(f"not a regular file: {relative_path}")
    return target


def hash_regular_file(path: str | Path) -> tuple[str, int]:
    """Return (sha256, size) for a regular file, refusing to follow symlinks."""
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise RuntimeIntegrityError(f"cannot open file for hashing: {exc.strerror}") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise RuntimeIntegrityError("refusing to hash a non-regular file")
        digest = sha256()
        size = 0
        with os.fdopen(fd, "rb", closefd=False) as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
                size += len(chunk)
    finally:
        os.close(fd)
    return digest.hexdigest(), size


@dataclass(frozen=True)
class BaselineEntry:
    """One protected file as recorded at baseline time."""

    relative_path: str
    sha256: str
    size_bytes: int
    permissions: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "relative_path": self.relative_path,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "permissions": self.permissions,
        }


@dataclass(frozen=True)
class GoldenBaseline:
    """A validated golden manifest plus its runtime scope binding."""

    scope_root: Path
    clean_copy_root: Path
    entries: tuple[BaselineEntry, ...]
    created_at_utc: str
    manifest_sha256: str
    schema_version: str = BASELINE_SCHEMA_VERSION

    def entry(self, relative_path: str) -> BaselineEntry | None:
        for item in self.entries:
            if item.relative_path == relative_path:
                return item
        return None

    def paths(self) -> tuple[str, ...]:
        return tuple(item.relative_path for item in self.entries)

    def require_entry(self, relative_path: str) -> BaselineEntry:
        entry = self.entry(relative_path)
        if entry is None:
            raise RuntimeIntegrityError(
                f"{relative_path!r} is not part of the golden baseline"
            )
        return entry

    def clean_copy_path(self, relative_path: str) -> Path:
        """Path of the independent clean copy for a recorded file."""
        self.require_entry(relative_path)
        root_real = os.path.realpath(self.clean_copy_root)
        if not os.path.isdir(root_real):
            raise RuntimeIntegrityError("clean copy root must be an existing directory")
        parts = _split_relative_path(relative_path)
        return _safe_join(root_real, "/".join((CLEAN_COPY_SUBDIR, *parts)))

    def to_manifest(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "created_at_utc": self.created_at_utc,
            "entries": [item.to_dict() for item in self.entries],
            "manifest_sha256": self.manifest_sha256,
        }

    def verify_manifest(self) -> bool:
        """Recompute the manifest digest and re-check every entry invariant."""
        payload = {
            "schema_version": self.schema_version,
            "created_at_utc": self.created_at_utc,
            "entries": [item.to_dict() for item in self.entries],
        }
        if self.schema_version != BASELINE_SCHEMA_VERSION:
            raise RuntimeIntegrityError("unsupported baseline schema version")
        if not self.entries:
            raise RuntimeIntegrityError("a golden baseline must record at least one file")
        seen: set[str] = set()
        for item in self.entries:
            _split_relative_path(item.relative_path)
            if item.relative_path in seen:
                raise RuntimeIntegrityError("duplicate baseline path")
            seen.add(item.relative_path)
            if not _HEX_64.match(item.sha256):
                raise RuntimeIntegrityError("baseline digest must be 64 lowercase hex characters")
            _require_int(item.size_bytes, "size_bytes", 0)
            _require_int(item.permissions, "permissions", 0, _MAX_PERMISSION_BITS)
            # Every recorded path must be a scope-relative path with no escape.
            # Current filesystem state (a symlink, a deletion) is the monitor's
            # business: a manifest stays valid while the files it describes are
            # being attacked, otherwise the attack would also invalidate the
            # reference used to detect it.
            _split_relative_path(item.relative_path)
        expected = sha256(canonical_json_bytes(payload)).hexdigest()
        if expected != self.manifest_sha256:
            raise RuntimeIntegrityError(
                "baseline manifest digest does not match its contents"
            )
        return True

    @classmethod
    def from_manifest(
        cls,
        manifest: dict[str, Any],
        *,
        scope_root: str | Path,
        clean_copy_root: str | Path,
    ) -> "GoldenBaseline":
        """Load a manifest and validate it before any use."""
        if not isinstance(manifest, dict):
            raise RuntimeIntegrityError("baseline manifest must be a JSON object")
        schema_version = _require_text(manifest.get("schema_version"), "schema_version")
        created_at_utc = _require_text(manifest.get("created_at_utc"), "created_at_utc")
        raw_entries = manifest.get("entries")
        if not isinstance(raw_entries, list) or not raw_entries:
            raise RuntimeIntegrityError("baseline manifest must list at least one entry")
        entries: list[BaselineEntry] = []
        for raw in raw_entries:
            if not isinstance(raw, dict):
                raise RuntimeIntegrityError("baseline entry must be a JSON object")
            if set(raw) != {"relative_path", "sha256", "size_bytes", "permissions"}:
                raise RuntimeIntegrityError("baseline entry has unexpected fields")
            entries.append(
                BaselineEntry(
                    relative_path=_require_text(raw["relative_path"], "relative_path"),
                    sha256=_require_text(raw["sha256"], "sha256"),
                    size_bytes=_require_int(raw["size_bytes"], "size_bytes", 0),
                    permissions=_require_int(
                        raw["permissions"], "permissions", 0, _MAX_PERMISSION_BITS
                    ),
                )
            )
        baseline = cls(
            scope_root=Path(scope_root),
            clean_copy_root=Path(clean_copy_root),
            entries=tuple(entries),
            created_at_utc=created_at_utc,
            manifest_sha256=_require_text(manifest.get("manifest_sha256"), "manifest_sha256"),
            schema_version=schema_version,
        )
        baseline.verify_manifest()
        return baseline


def _write_new_file(path: Path, data: bytes, mode: int) -> None:
    """Create a file that must not already exist, then write and fsync it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(str(path), flags, mode)
    try:
        with os.fdopen(fd, "wb", closefd=False) as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        os.close(fd)


def _independent_clean_root(scope_root: Path, clean_copy_root: Path) -> str:
    scope_real = os.path.realpath(scope_root)
    clean_real = os.path.realpath(clean_copy_root)
    if os.path.commonpath([scope_real, clean_real]) == scope_real:
        raise RuntimeIntegrityError(
            "the clean copy must live outside the monitored scope"
        )
    return clean_real


def build_golden_baseline(
    scope_root: str | Path,
    relative_paths: Iterable[str],
    clean_copy_root: str | Path,
    *,
    created_at_utc: str | None = None,
) -> GoldenBaseline:
    """Hash an explicit file list, keep a clean copy, and seal the manifest."""
    scope = Path(scope_root)
    if not scope.is_dir():
        raise RuntimeIntegrityError("scope root must be an existing directory")
    clean_root = Path(clean_copy_root)
    clean_root.mkdir(parents=True, exist_ok=True)
    clean_real = _independent_clean_root(scope, clean_root)

    listed = list(relative_paths)
    if not listed:
        raise RuntimeIntegrityError("the golden baseline needs an explicit file list")
    if len(set(listed)) != len(listed):
        raise RuntimeIntegrityError("the protected file list contains duplicates")

    entries: list[BaselineEntry] = []
    for relative_path in listed:
        target = resolve_scope_path(scope, relative_path, require_regular_file=True)
        info = os.stat(target, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            raise RuntimeIntegrityError(f"not a regular file: {relative_path}")
        digest, size = hash_regular_file(target)
        permissions = stat.S_IMODE(info.st_mode)
        parts = _split_relative_path(relative_path)
        copy_target = _safe_join(clean_real, "/".join((CLEAN_COPY_SUBDIR, *parts)))
        data = target.read_bytes()
        if sha256(data).hexdigest() != digest:
            raise RuntimeIntegrityError(
                f"file changed while the baseline was being built: {relative_path}"
            )
        _write_new_file(copy_target, data, 0o400)
        copy_digest, copy_size = hash_regular_file(copy_target)
        if copy_digest != digest or copy_size != size:
            raise RuntimeIntegrityError(
                f"clean copy does not match the protected file: {relative_path}"
            )
        entries.append(
            BaselineEntry(
                relative_path=relative_path,
                sha256=digest,
                size_bytes=size,
                permissions=permissions,
            )
        )

    stamp = created_at_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "schema_version": BASELINE_SCHEMA_VERSION,
        "created_at_utc": stamp,
        "entries": [item.to_dict() for item in entries],
    }
    baseline = GoldenBaseline(
        scope_root=scope,
        clean_copy_root=clean_root,
        entries=tuple(entries),
        created_at_utc=stamp,
        manifest_sha256=sha256(canonical_json_bytes(payload)).hexdigest(),
    )
    baseline.verify_manifest()
    return baseline


def write_baseline_manifest(baseline: GoldenBaseline, path: str | Path) -> Path:
    """Write the sealed manifest as deterministic JSON."""
    baseline.verify_manifest()
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        payload = canonical_json_bytes(baseline.to_manifest())
    except ProvenanceError as exc:  # pragma: no cover - defensive
        raise RuntimeIntegrityError(str(exc)) from exc
    destination.write_bytes(payload + b"\n")
    return destination


def load_baseline_manifest(
    path: str | Path,
    *,
    scope_root: str | Path,
    clean_copy_root: str | Path,
) -> GoldenBaseline:
    """Read a manifest from disk and validate it before returning it."""
    source = Path(path)
    if not source.is_file():
        raise RuntimeIntegrityError("baseline manifest file is missing")
    try:
        manifest = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeIntegrityError("baseline manifest is not readable JSON") from exc
    return GoldenBaseline.from_manifest(
        manifest, scope_root=scope_root, clean_copy_root=clean_copy_root
    )


def clean_copy_status(baseline: GoldenBaseline) -> dict[str, bool]:
    """Report, per recorded file, whether the clean copy still matches the baseline."""
    status: dict[str, bool] = {}
    for entry in baseline.entries:
        try:
            copy_path = baseline.clean_copy_path(entry.relative_path)
            if not copy_path.is_file():
                status[entry.relative_path] = False
                continue
            digest, size = hash_regular_file(copy_path)
        except RuntimeIntegrityError:
            status[entry.relative_path] = False
            continue
        status[entry.relative_path] = (
            digest == entry.sha256 and size == entry.size_bytes
        )
    return status
