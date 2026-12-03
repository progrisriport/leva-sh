"""Dev-only: verify curated examples in an OS sandbox.

Never shipped in the wheel and never imported by runtime packages (D-016).
"""

from __future__ import annotations

from leva.verify._exec import (
    DEFAULT_TIMEOUT,
    SANDBOX_EXEC,
    UNAVAILABLE,
    Verifier,
    VerifyResult,
    VerifyStatus,
)
from leva.verify._sandbox import MAX_OUTPUT, SANDBOX_PATH, SANDBOX_PROFILE

__all__ = [
    "DEFAULT_TIMEOUT",
    "MAX_OUTPUT",
    "SANDBOX_EXEC",
    "SANDBOX_PATH",
    "SANDBOX_PROFILE",
    "UNAVAILABLE",
    "Verifier",
    "VerifyResult",
    "VerifyStatus",
]
