"""Independent evidence verifier for NEXVITA research bundles.

Separate package on purpose: it does not import ``nexvita_immune``.
"""

from .verifier import (
    BundleVerifier,
    REQUIRED_FILES,
    VERIFIER_NAME,
    VERIFIER_VERSION,
    build_manifest,
    canonical_json,
    digest_bytes,
    digest_file,
    event_hash,
    manifest_hash,
)

__all__ = [
    "BundleVerifier",
    "REQUIRED_FILES",
    "VERIFIER_NAME",
    "VERIFIER_VERSION",
    "build_manifest",
    "canonical_json",
    "digest_bytes",
    "digest_file",
    "event_hash",
    "manifest_hash",
]
