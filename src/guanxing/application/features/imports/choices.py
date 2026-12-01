"""非交互导入的默认选择。"""

from __future__ import annotations

from collections.abc import Sequence

from guanxing.application.ports.device import DeviceInfo, RemoteFile
from guanxing.domain.errors import OuterKeyUnavailable
from guanxing.shared.errors import AppError
from guanxing.shared.progress import ProgressSink


class DefaultChoices:
    """不提问的实现：命令行用。所有选择都取默认值，默认值本身带一句提示。"""

    def __init__(self, progress: ProgressSink, *, serial: str | None = None,
                 allow_account_mismatch: bool = False) -> None:
        self.progress = progress
        self.serial = serial
        self.allow_account_mismatch = allow_account_mismatch

    def choose_device(self, devices: Sequence[DeviceInfo]) -> DeviceInfo | None:
        if self.serial:
            for item in devices:
                if item.serial == self.serial:
                    return item
            return devices[0]  # 不在线的情况 pick_device 已经提示过，这里不重复
        if len(devices) > 1:
            self.progress.warn(
                f'检测到 {len(devices)} 个模拟器，默认用 {devices[0].label}（可用 --serial 指定）'
            )
        return devices[0]

    def choose_save(self, files: Sequence[RemoteFile]) -> RemoteFile | None:
        """``list_saves`` 已按修改时间倒序，第一份就是最新的。"""
        return files[0]

    def confirm_scan(self, _exc: OuterKeyUnavailable) -> bool:
        self.progress.hint('本地没有外层密钥，改从进程内存里找（--mem off 可禁用）')
        return True

    def ask_manual_key(self, _exc: OuterKeyUnavailable) -> str | None:
        """命令行不追问密钥：缺就报错，让用户带 --outer-key 重跑。"""
        return None

    def confirm_database_account(self, message: str) -> None:
        if not self.allow_account_mismatch:
            raise AppError(message, hints=['核对输入，或加 --allow-account-mismatch 以数据库为准继续。'])
        self.progress.warn(message)

    def before_pull(self) -> None:
        """非交互：不预告耗时，进度行自己会说在拉什么。"""
        return None
