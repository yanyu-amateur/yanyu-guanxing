"""读取历史快照并发布到网页。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from guanxing.application.services.snapshots import Snapshot
from guanxing.shared.errors import AppError

from .publish import PublishWeb


def open_snapshot(
    snapshot: Snapshot, *, load: Callable[[Snapshot], dict | None], publish: PublishWeb
) -> Path | None:
    """从所选快照加载明文，与本次导入结果共用网页发布入口。"""
    data = load(snapshot)
    if data is None:
        raise AppError(f'快照里没有可用的 dat.json: {snapshot.dat_json}')
    return publish(data, snapshot.meta)
