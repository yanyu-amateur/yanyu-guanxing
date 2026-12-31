"""跨层数据契约"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from guanxing.shared.settings import MemMode


@dataclass(frozen=True)
class StepRecord:
    """流程中的一步，最终会写进 dat.meta.json 的 steps 数组。"""

    label: str
    value: str
    ok: bool = True


@dataclass(frozen=True)
class ParsedCapture:
    """解析器交给导入用例的数据。正文为空时由外部数据库提供存档。"""

    account: str = ''
    server: str = ''
    version: str = ''
    content: str = ''               # 已提取的存档正文
    content_source: str = ''        # 解析器给出的来源描述
    psw: str = ''                   # download.extra 解出的 psw
    steps: tuple[StepRecord, ...] = ()  # 解析器提供的诊断，可写入报告

    @property
    def has_save(self) -> bool:
        """解析器是否提供了可直接解码的存档正文。"""
        return bool(self.content)


# 兼容已按 README 编写的外部 HAR 解析器。
CaptureProbe = ParsedCapture


@dataclass(frozen=True)
class DeviceKeyContext:
    """一次设备取档对应的只读密钥输入位置，仅在本次导入流程中传递。"""

    serial: str
    package: str
    save_directory_id: str = ''


@dataclass(frozen=True)
class ImportOptions:
    """两条路线共用的解码与导出选项。"""

    runtime: str
    mem_mode: MemMode
    outer_key: str | None
    inner_key: str | None
    account: str | None
    server: str | None
    out_dir: Path | None
    name: str | None
    dry_run: bool
    device_key_context: DeviceKeyContext | None = None


@dataclass(frozen=True)
class CaptureInput:
    """HAR 路线选定的输入。缺少正文时由数据库提供存档。"""

    source: Path
    capture: ParsedCapture
    database: Path | None


@dataclass(frozen=True)
class ImportRequest:
    """一次「把某个输入变成存档」的请求。

    HAR 解析结果有正文时直接导入。缺少正文时，读取指定或从设备取得的数据库。
    """

    source: Path | None = None
    database: Path | None = None
    runtime: str = 'android'
    mem_mode: MemMode = MemMode.AUTO
    outer_key: str | None = None
    inner_key: str | None = None
    account: str | None = None
    server: str | None = None      # 区服号；从设备路径推出来，手工导入时可为空
    out_dir: Path | None = None
    name: str | None = None
    dry_run: bool = False
    allow_device: bool = False
    prefer_device: bool = False
    # 入口已解析 HAR 时，导入用例直接复用结果。
    probe: ParsedCapture | None = None

    def options(self) -> ImportOptions:
        """只把解码、导出需要的参数传给下游。"""
        return ImportOptions(
            runtime=self.runtime, mem_mode=self.mem_mode,
            outer_key=self.outer_key, inner_key=self.inner_key,
            account=self.account, server=self.server, out_dir=self.out_dir,
            name=self.name, dry_run=self.dry_run,
        )


@dataclass
class ImportOutcome:
    """导入结果。可变是刻意的：用例边跑边填 steps/warnings。"""

    ok: bool = False
    source: str = ''
    kind: str = 'har'               # har | local
    runtime: str = 'android'
    account: str = ''
    save_id: str = ''
    server: str = ''
    version: str = ''
    nick: str = ''
    marker: str = ''
    save_format: str = 'new'
    outer_key: str = ''
    inner_key: str = ''
    field_count: int = 0
    steps: list[StepRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    outputs: dict[str, Path] = field(default_factory=dict)
    # 明文存档 JSON —— 只给同进程内的后续步骤用，不进 meta.json
    data: dict[str, Any] | None = None
    # 抓包提供的 psw 只在内存中使用，导出时脱敏。
    psw: str = ''

    def add_step(self, label: str, value: str, *, ok: bool = True) -> None:
        self.steps.append(StepRecord(label=label, value=value, ok=ok))

    def warn(self, text: str) -> None:
        if text not in self.warnings:
            self.warnings.append(text)

    def to_meta(self) -> dict[str, Any]:
        """``dat.meta.json`` / ``__latestSaveMeta`` 的唯一来源（密钥已脱敏）。"""
        from guanxing import __version__
        from guanxing.shared.text import redact

        return {
            'schema_version': 1,
            'tool': {'name': 'guanxing', 'version': __version__},
            'source': self.source,
            'kind': self.kind,
            'runtime': self.runtime,
            'account': self.account,
            'save_id': self.save_id,
            'server': self.server,
            'version': self.version,
            'marker': self.marker,
            'save_format': self.save_format,
            'nick': self.nick,
            'field_count': self.field_count,
            'outer_key': redact(self.outer_key),
            'inner_key': redact(self.inner_key),
            'psw': redact(self.psw),
            'warnings': list(self.warnings),
            'steps': [{'label': s.label, 'value': s.value, 'ok': s.ok}
                      for s in self.steps],
        }
