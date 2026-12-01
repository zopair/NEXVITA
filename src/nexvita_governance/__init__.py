"""NEXVITA evidence-based governance PoC."""

from .module_contract import validate_module_manifest
from .promotion import (
    PromotionAuthorizationError,
    authorize_capability_promotion,
    authorize_module_promotion,
)

__all__ = [
    "PromotionAuthorizationError",
    "authorize_capability_promotion",
    "authorize_module_promotion",
    "validate_module_manifest",
]
