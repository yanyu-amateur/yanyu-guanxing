"""供界面调用的已装配用例。"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .dto import ImportOutcome, ImportRequest
from .features.imports.capture import ImportCapture
from .features.imports.local import ImportLocal
from .features.web.publish import PublishWeb
from .ports.interaction import Prompter
from .services.snapshots import Snapshot

ImportRoute = Callable[[ImportRequest, Prompter], ImportOutcome]


@dataclass(frozen=True)
class UseCases:
    defaults: ImportRequest
    local: ImportLocal
    capture: ImportCapture
    list_snapshots: Callable[[], list[Snapshot]]
    open_snapshot: Callable[[Snapshot], Path | None]
    publish: PublishWeb
    key_notes: Callable[[], list[str]]
    purge_save_cache: Callable[[], int]
