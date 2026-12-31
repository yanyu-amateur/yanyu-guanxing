"""外层存档密钥的确定性派生。"""
from __future__ import annotations

import hashlib

_DEVICE_SALT = 'kjie00o0'
_ACCOUNT_SALT = 'js9qf8me'
_DEVICE_SUFFIX = 'collect'
_DEVICE_PAD_TO = 64
_SHIFT = 10


def _easy_encode(value: str) -> bytes:
    raw = value.encode('utf-8')
    return bytes((byte + _SHIFT) & 0xFF for byte in raw[::-1])


def derive_outer_key(core: str, device_value: str) -> str:
    """由账号 core 与设备 yanyucache 推导 16 字符外层密钥。"""
    account = str(core).strip()
    device = str(device_value).strip()
    padded_device = 'b' * max(0, _DEVICE_PAD_TO - len(device)) + device

    device_half = hashlib.md5(
        _DEVICE_SALT.encode('ascii')
        + _easy_encode(padded_device + _DEVICE_SUFFIX)
    ).hexdigest()[-8:]
    account_half = hashlib.md5(
        _ACCOUNT_SALT.encode('ascii')
        + _easy_encode(account[::-1] + _DEVICE_SALT)
    ).hexdigest()[-8:]
    return device_half + account_half


__all__ = ['derive_outer_key']
