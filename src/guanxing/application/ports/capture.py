"""读取 HAR 文件的应用层接口。"""
from collections.abc import Callable
from pathlib import Path

from guanxing.domain.capture.har_model import HarModel

OpenCapture = Callable[[Path], HarModel]
