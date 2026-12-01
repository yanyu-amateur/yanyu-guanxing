"""用例：把明文存档写成网页能读的静态文件，并打开首页。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from guanxing.shared.progress import ProgressSink

INDEX_NAME = 'index.html'


@dataclass(frozen=True)
class PublishWeb:
    web_dir: Path
    write: Callable[[Path, dict | None, dict | None], Path]
    exists: Callable[[Path], bool]
    open_url: Callable[[str], bool]
    is_elevated: Callable[[], bool]
    progress: ProgressSink

    def __call__(self, data: dict | None, meta: dict | None) -> Path | None:
        """写入网页读取的存档并尝试打开首页。返回生成文件的路径。"""
        if not data:
            self.progress.warn('没有可注入网页的存档数据')
            return None

        target = self.write(self.web_dir.resolve(), data, meta)
        self.progress.step('已写入', f'{target}（双击 index.html 即可使用）')

        index = self.web_dir.resolve() / INDEX_NAME
        if not self.exists(index):
            self.progress.warn(f'没找到 {index}，请手动打开')
            return target
        if self.is_elevated():
            self.progress.warn(
                '当前是管理员权限运行，浏览器可能收不到打开的请求；建议用普通权限运行本工具'
            )
        if not self.open_url(index.as_uri()):
            self.progress.warn(
                f'没能自动打开浏览器（可能主进程是管理员权限，或浏览器正忙），请手动打开：{index}'
            )
        return target
