"""现有 HAR 协议的兼容解析。"""

from __future__ import annotations

from guanxing.application.dto import ParsedCapture, StepRecord
from guanxing.application.packs import CryptoStack
from guanxing.domain.capture.har_model import HarModel
from guanxing.domain.errors import OuterKeyUnavailable
from guanxing.shared.errors import HarError
from guanxing.shared.progress import ProgressSink
from guanxing.shared.text import redact

from .legacy_entries import LegacyEntries

# 存档体量在百 KB 以上，小于这个的 upload 请求不可能装下它；
# 设这个阈值是为了不去白解 uploadPower / uploadLocation 这类小请求（每条 0.3~0.8s）。
MIN_UPLOAD_CHARS = 64_000


def normalize_version(raw: str | int | None) -> str:
    """``73570`` → ``00073570``；非法值返回空串。"""
    text = '' if raw is None else str(raw).strip()
    if not text.isdigit():
        return ''
    return text.zfill(8)


def find_embedded_content(
    har: LegacyEntries,
    crypto: CryptoStack,
    real_key: str,
    progress: ProgressSink,
) -> tuple[str | None, str]:
    """在 HAR 的 upload 请求体里找存档（只有旧版 HAR 会有）。

    Args:
        har: 抓包读取端口。
        crypto: 密钥与解密那一包。
        real_key: 本次会话的 realKey。
        progress: 进度上报。
    Returns:
        ``(content, 来源说明)``；没找到时返回 ``(None, '')``。
    """
    for entry in har.upload_bodies(min_chars=MIN_UPLOAD_CHARS):
        command = har.command_of(entry) or '（无命令）'
        content = crypto.decoder.content_from_upload(har.body_text(entry), real_key)
        if content is not None:
            progress.debug(f'{command} 的请求体解出了存档（{len(content):,} 字符）')
            return content, f'upload（{command}）'
        progress.debug(f'{command} 的请求体解不开，跳过')
    return None, ''


def parse_legacy(
    document: HarModel,
    crypto: CryptoStack,
    progress: ProgressSink,
) -> ParsedCapture:
    """读取旧版 upload 内嵌存档和 download 辅助信息。"""
    har = LegacyEntries(document.log.entries)
    account = (har.account() or '').strip()
    k_header = har.k_header() or ''
    if not account:
        raise HarError('HAR 里没有 acc 请求头（建议从打开游戏之前开始抓包）')
    if not k_header:
        raise HarError('HAR 里没有带 k 的响应头（请从打开游戏之前开始抓包）')

    real_key = crypto.deriver.derive(account, k_header)['real_key']
    if not real_key:
        raise HarError('HAR 中的 k 响应头无法识别')
    found, where = find_embedded_content(har, crypto, real_key, progress)
    content = found or ''
    if content:
        progress.step('HAR 自带存档', where)

    psw = ''
    payload = har.download_payload()
    if payload:
        psw = crypto.decoder.psw_from_download(payload, real_key)

    if payload is None and not content:
        raise OuterKeyUnavailable(
            'HAR 里没有可用的 download 响应：upload3 的 body 由 RSA 包裹的'
            '一次性会话密钥加密，离线解不开，只能靠 download',
            command='download',
            retry_with_outer_key=False,
        )

    steps = [StepRecord('realKey', redact(real_key))]
    if payload is not None and not psw:
        steps.append(StepRecord('download 响应', '有，但解不出 psw'))
    return ParsedCapture(
        account=account,
        server=har.server() or '',
        version=normalize_version(har.client_version()),
        content=content,
        content_source=where,
        psw=psw,
        steps=tuple(steps),
    )
