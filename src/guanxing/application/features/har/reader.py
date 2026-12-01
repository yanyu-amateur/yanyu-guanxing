"""按注册顺序在同一份 HAR 文档上选择解析器。"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from guanxing.application.dto import ParsedCapture
from guanxing.application.ports.capture import OpenCapture
from guanxing.domain.capture.har_model import HarModel
from guanxing.shared.errors import HarError

CaptureParser = Callable[[HarModel], ParsedCapture | None]


def analyze_capture(
    path: Path, open_capture: OpenCapture, parsers: Sequence[CaptureParser]
) -> ParsedCapture:
    """打开一次文件。解析器返回 None 表示不适用，已识别格式的错误原样传出。"""
    document = open_capture(path)
    for parse in parsers:
        result = parse(document)
        if result is not None:
            return result
    raise HarError('没有解析器能识别这份 HAR')
