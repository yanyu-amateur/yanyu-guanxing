"""本地或设备数据库导入。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from guanxing.application.dto import ImportOptions, ImportOutcome, ImportRequest
from guanxing.application.packs import CryptoStack
from guanxing.application.ports.interaction import Prompter
from guanxing.domain.save import naming
from guanxing.shared.errors import AppError, DBError
from guanxing.shared.progress import ProgressSink

from .decode import decode_save
from .device_source import DeviceSource
from .retry import decode_with_retry


@dataclass(frozen=True)
class ImportLocal:
    decode: Callable[[ImportOptions, Path | None], ImportOutcome]
    device_source: DeviceSource
    progress: ProgressSink

    def __call__(self, request: ImportRequest, choices: Prompter) -> ImportOutcome:
        """优先使用指定的数据库，只有缺少路径并允许取档时才访问设备。"""
        path = request.database or request.source
        options = request.options()

        def import_database(database: Path | None, options: ImportOptions) -> ImportOutcome:
            return decode_with_retry(
                options, choices, call=lambda attempt: self.decode(attempt, database),
                progress=self.progress,
            )

        if path is not None:
            if request.prefer_device:
                self.progress.hint(f'已按你给的路径读取存档，跳过模拟器：{path.name}')
            return import_database(path, options)
        if not request.allow_device:
            return import_database(None, options)
        with self.device_source(choices) as picked:
            return import_database(
                picked.local,
                replace(
                    options,
                    server=options.server or picked.server,
                    device_key_context=picked.key_context,
                ),
            )


def decode_local(
    req: ImportOptions,
    db_path: Path | None,
    *,
    crypto: CryptoStack,
    read_row: Callable[[Path], dict[str, str]],
    export: Callable[[ImportOutcome, ImportOptions], None],
) -> ImportOutcome:
    """从 dat.db 还原存档。"""
    if db_path is None:
        raise AppError('local 模式需要提供 dat.db 路径')

    row = read_row(db_path)
    content = row.get('content') or ''
    if not content:
        raise DBError(f'{db_path} 的 save 表里没有 content')

    out = ImportOutcome(kind='local', source=str(db_path), runtime=req.runtime)
    out.save_id = (row.get('id') or '').strip()
    out.server = (req.server or naming.server_of(str(db_path))).strip()
    out.add_step('存档 id', out.save_id[:16] + '…' if out.save_id else '（空）')
    if out.server:
        out.add_step('区服', out.server)

    decode_save(content, req, out, crypto)
    export(out, req)
    return out
