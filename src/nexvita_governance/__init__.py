"""NEXVITA evidence-based governance PoC."""

from .module_contract import validate_module_manifest
from .capability_factory import (
    CapabilityFactoryError,
    finalize_capability_manifest,
    generate_capability_scaffold,
)
from .promotion import (
    PromotionAuthorizationError,
    authorize_capability_promotion,
    authorize_module_promotion,
)

__all__ = [
    "CapabilityFactoryError",
    "generate_capability_scaffold",
    "finalize_capability_manifest",
    "PromotionAuthorizationError",
    "authorize_capability_promotion",
    "authorize_module_promotion",
    "validate_module_manifest",
]
