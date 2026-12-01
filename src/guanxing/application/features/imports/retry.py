"""一个来源内部的重试策略。重试只替换请求，保留选定的数据库和 HAR 解析结果。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from guanxing.application.dto import ImportOptions, ImportOutcome
from guanxing.application.ports.interaction import Prompter
from guanxing.domain.errors import REASON_NEEDS_MEMORY, OuterKeyUnavailable
from guanxing.shared.progress import ProgressSink
from guanxing.shared.settings import MemMode
from guanxing.shared.text import redact

Decode = Callable[[ImportOptions], ImportOutcome]


def decode_with_retry(
    req: ImportOptions, choices: Prompter, *, call: Decode, progress: ProgressSink
) -> ImportOutcome:
    """执行解档，遇到可重试的错误时由调用方提供选择。"""
    try:
        return call(req)
    except OuterKeyUnavailable as exc:
        if exc.tag == REASON_NEEDS_MEMORY:
            if choices.confirm_scan(exc):
                progress.step('内存扫描', '只读取游戏进程内存，不修改存档')
                return call(replace(req, mem_mode=MemMode.FORCE))
            progress.hint('已跳过内存扫描；也可以改用手工粘贴外层密钥')
        elif exc.psw_available or not exc.retry_with_outer_key:
            # 已经拿到 psw、只差 dat.db 时，追问外层密钥没用；
            # 抓包根本没拿到 psw（离线走不通）时，追问也没用，该去模拟器。
            raise exc

        key = (choices.ask_manual_key(exc) or '').strip()
        if not key:
            raise exc
        progress.step('外层密钥', redact(key))
        return call(replace(req, outer_key=key))
