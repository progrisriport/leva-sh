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
from leva.verify._report import (
    Job,
    ModeStats,
    curated_jobs,
    format_result,
    format_stats,
    format_summary,
    mode_stats,
    tldr_jobs,
)
from leva.verify._sandbox import MAX_OUTPUT, SANDBOX_PATH, SANDBOX_PROFILE
from leva.verify._static import STANDARD_PATH_DIRS, StaticChecker

__all__ = [
    "DEFAULT_TIMEOUT",
    "MAX_OUTPUT",
    "SANDBOX_EXEC",
    "SANDBOX_PATH",
    "SANDBOX_PROFILE",
    "STANDARD_PATH_DIRS",
    "UNAVAILABLE",
    "Job",
    "ModeStats",
    "StaticChecker",
    "Verifier",
    "VerifyResult",
    "VerifyStatus",
    "curated_jobs",
    "format_result",
    "format_stats",
    "format_summary",
    "mode_stats",
    "tldr_jobs",
]
