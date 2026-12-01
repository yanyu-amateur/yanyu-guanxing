"""设备存档的借用期限，成功后清理，失败时保留现场。"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

from guanxing.application.ports.fs import SaveCacheFiles
from guanxing.application.ports.interaction import Prompter
from guanxing.application.services.device_saves import Picked, discard, hint_leftover
from guanxing.shared.errors import CancelledError
from guanxing.shared.progress import ProgressSink

PullSave = Callable[[Prompter], Picked | None]
DeviceSource = Callable[[Prompter], AbstractContextManager[Picked]]


@contextmanager
def borrowed_save(choices: Prompter, *, pull: PullSave, fs: SaveCacheFiles,
                  progress: ProgressSink) -> Iterator[Picked]:
    """只管理本次从设备拉取的副本。调用方传入的本地数据库始终归调用方所有。"""
    choices.before_pull()
    progress.step('存档来源', '模拟器上的 dat.db')
    picked = pull(choices)
    if picked is None:
        raise CancelledError('已取消')
    try:
        yield picked
    except (Exception, KeyboardInterrupt):
        hint_leftover(picked.local, progress=progress)
        raise
    else:
        discard(fs, picked.local, progress=progress)
