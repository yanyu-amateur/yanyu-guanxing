"""导入用例需要调用方作出的选择。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from guanxing.application.ports.device import DeviceInfo, RemoteFile
from guanxing.domain.errors import OuterKeyUnavailable


class Prompter(Protocol):
    """导入用例与调用方之间的选择和确认。"""

    def choose_device(self, devices: Sequence[DeviceInfo]) -> DeviceInfo | None:
        """多台设备时选一台；返回 None 表示用户放弃。"""
        ...

    def choose_save(self, files: Sequence[RemoteFile]) -> RemoteFile | None:
        """多份存档时选一份；返回 None 表示用户放弃。"""
        ...

    def confirm_scan(self, exc: OuterKeyUnavailable) -> bool:
        """缺外层密钥时，问是否允许扫进程内存。"""
        ...

    def ask_manual_key(self, exc: OuterKeyUnavailable) -> str | None:
        """缺外层密钥时，问要不要手填；返回 None 表示不填。"""
        ...

    def confirm_database_account(self, message: str) -> None:
        """确认以数据库身份继续导入。拒绝时抛出应用错误或取消异常。"""
        ...

    def before_pull(self) -> None:
        """真正开始取档前的预告（说不说取决于入口）。"""
        ...
