"""导入用例的解码、存储和设备依赖。"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from guanxing.domain.protocol.keys import ProtocolKeyDeriver

from .ports.capture import OpenCapture
from .ports.device import DeviceGateway
from .ports.fs import WorkspaceFileSystem
from .ports.keystore import KeyStore
from .ports.savedb import DBProcessor
from .services.outer_key_resolver import OuterKeyResolver
from .services.output_layout import OutputLayout
from .services.save_decoder import SaveDecoder


@dataclass(frozen=True)
class CryptoStack:
    """解码服务和密钥存储。"""

    keystore: KeyStore
    deriver: ProtocolKeyDeriver
    decoder: SaveDecoder
    outer_keys: OuterKeyResolver
    hunt_inner_key: Callable[..., str] | None = None


@dataclass(frozen=True)
class StorageStack:
    """导入所需的文件、数据库、抓包读取和快照输出。"""

    fs: WorkspaceFileSystem
    layout: OutputLayout
    open_savedb: Callable[[Path], DBProcessor]
    open_capture: OpenCapture
    cache_dir: Path = field(default_factory=lambda: Path('_cache'))
    clock: Callable[[], datetime] = datetime.now


def _unbound(name: str, owner: str) -> Any:
    """占位默认值：没接实现就明确报错。"""
    def _fail(*_args: object, **_kwargs: object) -> Any:
        raise RuntimeError(f'{owner}.{name} 未接线（应由 bootstrap 注入）')
    return _fail


@dataclass(frozen=True)
class DeviceStack:
    """打开设备并记录本次选择。"""

    open_device: Callable[..., DeviceGateway]
    # 后续设备操作须使用同一实例。
    use_serial: Callable[[str], None] = field(
        default_factory=lambda: _unbound('use_serial', 'DeviceStack'))
    remember: Callable[..., None] = field(
        default_factory=lambda: _unbound('remember', 'DeviceStack'))


__all__ = ['CryptoStack', 'DeviceStack', 'StorageStack']
