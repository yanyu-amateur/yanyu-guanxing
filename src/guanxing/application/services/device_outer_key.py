"""从本次取档设备的只读偏好中构造外层密钥候选。"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from collections.abc import Callable

from guanxing.application.dto import DeviceKeyContext
from guanxing.application.ports.device import DeviceGateway
from guanxing.domain.keys.outer import derive_outer_key

_DEVICE_RE = re.compile(r'name=["\']yanyucache["\'][^>]*>\s*([0-9A-Za-z]{16})\s*<')
_CORE_RE = re.compile(r'name=["\']myuseserver["\'][^>]*>\s*([^<]*)')
_TOKEN_RE = re.compile(r'[A-Za-z0-9_-]{4,}')
_BASE64_RE = re.compile(r'[A-Za-z0-9+/_=-]{16,}')


class DeviceOuterKeySource:
    """只在向导已选定设备取档时读取该包的密钥派生输入。"""

    def __init__(self, open_device: Callable[..., DeviceGateway]) -> None:
        self._open_device = open_device

    def __call__(self, context: DeviceKeyContext, save_id: str) -> list[str]:
        gateway = self._open_device(serial=context.serial)
        gateway.ensure_root()
        text = gateway.read_key_preferences(context.package)
        return outer_key_candidates(
            text, save_id=save_id, save_directory_id=context.save_directory_id,
        )


def outer_key_candidates(
    text: str,
    *,
    save_id: str = '',
    save_directory_id: str = '',
) -> list[str]:
    """解析偏好中的设备值/账号，并用存档身份匹配可读文本候选。"""
    devices = list(dict.fromkeys(_DEVICE_RE.findall(text)))
    if not devices:
        return []

    cores: list[str] = []
    for encoded in _CORE_RE.findall(text):
        decoded = _decode_base64_text(encoded)
        if decoded is None:
            continue
        try:
            records = json.loads(decoded)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(records, list):
            continue
        for record in records:
            if isinstance(record, dict) and record.get('id'):
                core = str(record['id']).strip()
                if core and core not in cores:
                    cores.append(core)

    expected_save_id = save_id.lower()
    expected_directory_id = save_directory_id.lower()
    if expected_save_id or expected_directory_id:
        text_pool = [text]
        for encoded in _BASE64_RE.findall(text):
            decoded = _decode_base64_text(encoded)
            if decoded is not None:
                text_pool.append(decoded)
        for pool in text_pool:
            for candidate in _TOKEN_RE.findall(pool):
                hashes = (
                    hashlib.md5(candidate.encode('utf-8')).hexdigest(),
                    hashlib.md5(('lj' + candidate).encode('utf-8')).hexdigest(),
                )
                if (
                    (expected_save_id and hashes[0] == expected_save_id)
                    or (expected_directory_id and hashes[1] == expected_directory_id)
                ) and candidate not in cores:
                    cores.append(candidate)

    return list(dict.fromkeys(
        derive_outer_key(core, device)
        for device in devices
        for core in cores
    ))


def _decode_base64_text(value: str) -> str | None:
    compact = re.sub(r'\s+', '', value).replace('-', '+').replace('_', '/')
    if not compact:
        return None
    compact += '=' * ((4 - len(compact) % 4) % 4)
    try:
        return base64.b64decode(compact, validate=False).decode('utf-8')
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None


__all__ = ['DeviceOuterKeySource', 'outer_key_candidates']
