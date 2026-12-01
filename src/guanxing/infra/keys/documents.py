"""当前版本的密钥表与 JSON 字段的映射。文件读写和迁移由存储实现负责。"""
from guanxing.domain.keys.table import KeyTable

from .migrate import CURRENT_SCHEMA, LOCAL_SCHEMA


def apply_shared_keys(table: KeyTable, data: dict) -> None:
    for channel, suffixes in (data.get('channel_suffix_table') or {}).items():
        for suffix in suffixes:
            table.add_channel_suffix(channel, suffix)
    for version, psw in (data.get('version_psw_table') or {}).items():
        table.add_version_psw(version, psw)


def shared_keys_document(table: KeyTable) -> dict:
    description = [
        "内层密钥表（可以任人分享、任意提交，与账号无关）",
        "内层密钥 inner_key = psw(8) + suffix(8)",
        "channel_suffix_table:  渠道 -> 内层密钥后缀suffix",
        "version_psw_table:     版本号 -> 内层密钥的 8 位 psw 半段",
        "版本更新时, psw(8) 会变更, suffix(8) 基本不会变更",
        "schema_version: 文件格式版本；工具升级时会自动迁移，并把旧文件另存为 .bak",
    ]
    return {
        "_说明": description,
        "schema_version": CURRENT_SCHEMA,
        "channel_suffix_table": table.channel_suffixes,
        "version_psw_table": table.version_psw,
    }


def apply_local_keys(table: KeyTable, data: dict) -> None:
    for account, keys in (data.get('outer_keys_by_acc') or {}).items():
        for key in keys:
            table.add_outer_key_by_acc(account, key)
    for save_id, keys in (data.get('outer_keys_by_id') or {}).items():
        for key in keys:
            table.add_outer_key_by_id(save_id, key)
    for runtime, items in (data.get('outer_halves_by_runtime') or {}).items():
        for half in items:
            table.add_outer_half(runtime, half)


def local_keys_document(table: KeyTable, env: dict[str, str]) -> dict:
    description = [
        "本地密钥缓存，可能包含多台设备的数据。",
        "outer_keys_by_acc: 账号对应的外层密钥列表",
        "outer_keys_by_id: 存档 ID 对应的外层密钥列表",
        "outer_halves_by_runtime: 按平台保存的已验证外层片段",
        "adb / serial / pkg:    上次用的 adb 环境；留空就自动发现",
        "schema_version: 文件格式版本；工具升级时会自动迁移，并把旧文件另存为 .bak",
    ]
    return {
        "_说明": description,
        "schema_version": LOCAL_SCHEMA,
        "outer_keys_by_acc": table.outer_keys_by_acc,
        "outer_keys_by_id": table.outer_keys_by_id,
        "outer_halves_by_runtime": table.outer_halves,
        **env,
    }
