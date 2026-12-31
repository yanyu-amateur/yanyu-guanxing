"""从 HAR 导入存档。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from guanxing.application.dto import (
    CaptureInput,
    ImportOptions,
    ImportOutcome,
    ImportRequest,
    ParsedCapture,
)
from guanxing.application.packs import CryptoStack
from guanxing.application.ports.interaction import Prompter
from guanxing.domain.errors import OuterKeyUnavailable
from guanxing.domain.save.identity import save_id_for_account
from guanxing.domain.save.naming import server_of
from guanxing.shared.errors import AppError, DBError
from guanxing.shared.progress import ProgressSink
from guanxing.shared.text import redact

from .decode import decode_save
from .device_source import DeviceSource
from .retry import decode_with_retry


@dataclass(frozen=True)
class ImportCapture:
    analyze: Callable[[Path], ParsedCapture]
    decode: Callable[[CaptureInput, ImportOptions, Prompter], ImportOutcome]
    device_source: DeviceSource
    progress: ProgressSink

    def __call__(self, request: ImportRequest, choices: Prompter) -> ImportOutcome:
        """先解析 HAR，再为缺少存档正文的结果选择数据库。"""
        if request.source is None:
            raise AppError('capture 模式需要提供 HAR 文件路径')
        capture = request.probe or self.analyze(request.source)
        inputs = CaptureInput(request.source, capture, request.database)
        options = request.options()
        self.progress.step('抓包版本', capture.version or '（未抓到）')
        if capture.account:
            self.progress.step('抓包账号', capture.account)
        if capture.has_save:
            self.progress.step('存档来源', capture.content_source or 'HAR')
        elif request.database is not None:
            self.progress.step('存档来源', f'dat.db（{request.database.name}）')
        elif request.allow_device:
            with self.device_source(choices) as picked:
                return self.decode(
                    replace(inputs, database=picked.local),
                    replace(
                        options,
                        server=picked.server or options.server,
                        device_key_context=picked.key_context,
                    ),
                    choices,
                )
        return self.decode(inputs, options, choices)


def _confirm_account_conflicts(
    save_id: str, capture_account: str, requested_account: str | None,
    choices: Prompter, outcome: ImportOutcome,
) -> None:
    """有可核对的存档 ID 时，分别验证抓包账号和显式指定的账号。"""
    if not save_id:
        return
    conflicts = []
    for label, account in (('HAR 账号', capture_account), ('指定账号', requested_account)):
        account = (account or '').strip()
        if account and save_id_for_account(account) != save_id.lower():
            conflicts.append(label)
    if conflicts:
        message = f'{"、".join(conflicts)}与 dat.db 的存档 ID 不符。HAR 仅提供 psw，存档以数据库为准。'
        choices.confirm_database_account(message)
        outcome.warn(message)


def decode_capture(
    inputs: CaptureInput,
    options: ImportOptions,
    choices: Prompter,
    *,
    crypto: CryptoStack,
    read_row: Callable[[Path], dict[str, str]],
    export: Callable[[ImportOutcome, ImportOptions], None],
    progress: ProgressSink,
) -> ImportOutcome:
    """确认正文来源和账号后执行解码，重试复用已读取的正文。"""
    capture = inputs.capture

    outcome = ImportOutcome(kind='har', source=str(inputs.source), runtime=options.runtime)
    outcome.steps.extend(capture.steps)
    outcome.psw = capture.psw
    if capture.psw:
        outcome.add_step('psw', redact(capture.psw))
    if capture.version:
        outcome.add_step('抓包版本', capture.version)

    if capture.has_save:
        content = capture.content
        outcome.add_step('存档来源', capture.content_source or 'HAR')
        outcome.account = (options.account or capture.account).strip()
        outcome.save_id = save_id_for_account(outcome.account) if outcome.account else ''
        outcome.server = (options.server or capture.server).strip()
    else:
        database = inputs.database
        if database is None:
            raise OuterKeyUnavailable(
                'HAR 中没有存档正文，请用 --db 指定 dat.db',
                psw_available=bool(capture.psw), command='download', retry_with_outer_key=False,
            )
        row = read_row(database)
        content = row.get('content') or ''
        if not content:
            raise DBError(f'{database.name} 的 save 表里没有 content')
        outcome.source = str(database)
        outcome.add_step('辅助 HAR', str(inputs.source))
        outcome.add_step('存档来源', f'dat.db（{database.name}）')
        outcome.save_id = (row.get('id') or '').strip()
        outcome.server = (server_of(str(database)) or options.server or '').strip()
        _confirm_account_conflicts(outcome.save_id, capture.account, options.account, choices, outcome)

    # 混合导入只按数据库身份查缓存。解出的 EncryptID 负责补齐账号。
    decode_options = options if capture.has_save else replace(options, account=None)

    def decode(attempt: ImportOptions) -> ImportOutcome:
        decode_save(content, attempt, outcome, crypto)
        return outcome

    had_source_id = bool(outcome.save_id)
    decode_with_retry(decode_options, choices, call=decode, progress=progress)
    if not capture.has_save and not had_source_id:
        # 旧数据库可能缺少行 ID；能从正文恢复身份时在导出前补做核对。
        _confirm_account_conflicts(outcome.save_id, capture.account, options.account, choices, outcome)
        if not outcome.save_id:
            outcome.warn('数据库缺少存档 ID，正文也没有账号，无法核对抓包账号。')
    if outcome.account:
        outcome.add_step('账号', outcome.account)
    export(outcome, decode_options)
    return outcome
