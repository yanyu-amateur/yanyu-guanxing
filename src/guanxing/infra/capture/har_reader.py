"""从磁盘读取并校验 HAR 文档。"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from guanxing.domain.capture.har_model import HarModel
from guanxing.shared.errors import HarError


def read_har(path: Path) -> HarModel:
    """返回已校验的 HAR。错误中只包含位置和字段名。"""
    try:
        with path.open(encoding='utf-8-sig') as stream:
            raw = json.load(stream)
    except OSError as exc:
        raise HarError(f'读不到 HAR 文件: {path}') from exc
    except (ValueError, UnicodeError) as exc:
        raise HarError(f'HAR 文件不是有效的 UTF-8 JSON: {path}') from exc

    try:
        document = HarModel.model_validate(raw)
    except ValidationError as exc:
        fields = ['.'.join(map(str, error['loc'])) for error in exc.errors()[:3]]
        raise HarError(f'HAR 结构不完整: {path}', hint='请检查字段 ' + '、'.join(fields)) from exc
    if not document.log.entries:
        raise HarError(f'HAR 文件 {path} 没有任何请求/响应条目')
    return document
