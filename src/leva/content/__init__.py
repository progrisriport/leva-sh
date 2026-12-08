"""Load and strictly validate curated YAML and the tldr snapshot; content version; attribution."""

from __future__ import annotations

from leva.content._policy import (
    EXEC_DENYLIST,
    Argv,
    is_destructive,
    own_arguments,
    simple_commands,
)
from leva.content._schema import (
    HELP_PROFILES,
    TLDR_PLATFORMS,
    VERIFY_MODES,
    ContentRecord,
    CuratedCommand,
    ExampleSpec,
    HelpProbe,
    TldrExample,
    TldrPage,
    VerifyMode,
    VerifySpec,
)
from leva.content._tldr_provider import TldrSnapshotProvider
from leva.content._validate import validate_command
from leva.content._version import attribution_text, content_version, default_root
from leva.content._yaml_provider import ContentProvider, CuratedYamlProvider

__all__ = [
    "EXEC_DENYLIST",
    "HELP_PROFILES",
    "TLDR_PLATFORMS",
    "VERIFY_MODES",
    "Argv",
    "ContentProvider",
    "ContentRecord",
    "CuratedCommand",
    "CuratedYamlProvider",
    "ExampleSpec",
    "HelpProbe",
    "TldrExample",
    "TldrPage",
    "TldrSnapshotProvider",
    "VerifyMode",
    "VerifySpec",
    "attribution_text",
    "content_version",
    "default_root",
    "is_destructive",
    "own_arguments",
    "simple_commands",
    "validate_command",
]
