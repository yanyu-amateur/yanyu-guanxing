"""内置协议表。调用方获取副本后可合并本地数据。"""
from __future__ import annotations

BUILTIN_CHANNEL_SUFFIXES: dict[str, tuple[str, ...]] = {
    'android': ('po06ewkx', 'meeo0wmk'),
    'ios': ('yoqkmrtj',),
    'test_server': ('cgkmi4cq',),
}

# 外层半段与设备、账号相关，内置表留空。
BUILTIN_OUTER_HALVES: dict[str, tuple[str, ...]] = {}


BUILTIN_VERSION_PSW: dict[str, str] = {
    '00072280': 'hjo0e3q9',
    '00072288': 'jkds85we',
    '00072294': 'juhycd8e',
    '00073288': '90qabeon',
    '00073302': 'njglp5lv',
    '00073314': 'jkimeicc',
    '00073315': 'u6cgjphe',
    '00073420': 'n0b06b00',
    '00073440': 'pon1dxg7',
    '00073460': 'u52kw6lb',
    '00073570': 'xi9iz9h4',
    '00073670': 'omr2iyuo',
    "00073820": "omr2iyuo",
    # '00073645': '15fgt27w',
    # '00073659': 'dasf34df',
    # '00073661': 'wmjhuy6d',
}

def channel_suffixes() -> dict[str, list[str]]:
    """渠道后缀的可变副本（每个调用方各拿一份，互不影响）。"""
    return {channel: list(suffixes) for channel, suffixes in BUILTIN_CHANNEL_SUFFIXES.items()}


def version_psw() -> dict[str, str]:
    """版本->psw 的可变副本。"""
    return dict(BUILTIN_VERSION_PSW)


def outer_halves() -> dict[str, list[str]]:
    """外层密钥已学到的 8 位半段（可变副本，按 runtime 分组）。"""
    return {runtime: list(items) for runtime, items in BUILTIN_OUTER_HALVES.items()}


__all__ = [
    'BUILTIN_CHANNEL_SUFFIXES',
    'BUILTIN_OUTER_HALVES',
    'BUILTIN_VERSION_PSW',
    'channel_suffixes',
    'outer_halves',
    'version_psw',
]
