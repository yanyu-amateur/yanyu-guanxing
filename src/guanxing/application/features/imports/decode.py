"""解码服务与候选密钥的既有回退顺序。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from guanxing.application.dto import ImportOptions, ImportOutcome
from guanxing.application.packs import CryptoStack
from guanxing.application.services.save_decoder import DecodedSave
from guanxing.domain.errors import InnerKeyMissing, InnerKeyUnavailable
from guanxing.domain.save.identity import save_id_for_account
from guanxing.shared.settings import MemMode
from guanxing.shared.text import redact


def decode_with_hunt(
    crypto: CryptoStack,
    content: str,
    *,
    runtime: str = 'android',
    outer_key: str,
    inner_key: str | None = None,
    psw: str = '',
    mem_mode: MemMode = MemMode.AUTO,
) -> DecodedSave:
    """解内层，解不开就先拿抓包 psw 试，再退到扫内存；密钥一律先在内存里试通才落表。

    Args:
        crypto: 密钥与解密那一包。
        content: dat.db 里的 content。
        runtime: 平台，决定渠道后缀优先级。
        outer_key: 外层密钥。
        inner_key: 用户显式指定的内层密钥。
        psw: 本次抓包学到的 psw，只有前 8 位，后缀还得查表或扫内存。
        mem_mode: auto/force/off；off 时绝不去扫内存，直接把解不开报上去。
    Returns:
        解码结果，含明文、版本与内外层密钥。
    Raises:
        InnerKeyMissing: 表和内存都没找到可用内层密钥。
    """

    def _decode(explicit: str | None = None, extra: Sequence[str] = ()) -> DecodedSave:
        return crypto.decoder.decode_content(
            content,
            runtime=runtime,
            outer_key=outer_key,
            inner_key=explicit or inner_key,
            extra_keys=extra,
        )

    try:
        return _decode()
    except InnerKeyMissing as exc:
        # 1) 抓包学到的 psw：只拼候选在内存里试，解开了才认这个 psw
        if psw:
            extra = crypto.decoder.envelope.candidates_from(psw, runtime)
            try:
                decoded = _decode(extra=extra)
            except InnerKeyMissing:
                pass
            else:
                # 版本号取自刚解开的存档，而不是抓包头的 ver
                crypto.keystore.remember_inner(decoded.version, psw)
                return decoded

        # 2) 表里也没有 → 去进程内存里挖整把钥匙（--mem off 时不挖）
        hunt = crypto.hunt_inner_key
        if hunt is None or not mem_mode.may_scan:
            raise

        _version, body = crypto.decoder.inner_body(content, outer_key=outer_key)
        try:
            found = hunt(exc.version, body, runtime=runtime)
        except InnerKeyUnavailable as hunt_exc:
            # 扫描压根没跑起来（游戏没开 / 没 root）：把原因带上去，
            raise InnerKeyMissing(
                version=exc.version,
                runtime=runtime,
                marker=exc.marker,
                tried=exc.tried,
                fmt=exc.format,
                extra_hint=f'内存扫描没能进行：{hunt_exc.reason}',
                table_value=exc.table_value,
                table_source=exc.table_source,
            ) from hunt_exc
        if not found:
            raise
        decoded = _decode(found)
        crypto.keystore.remember_inner_key(decoded.version, found, runtime)
        return decoded


def apply_decoded_save(out: ImportOutcome, decoded: DecodedSave) -> None:
    """把解码结果搬进 outcome。"""
    out.version = decoded.version
    out.inner_key = decoded.inner_key
    out.marker = decoded.marker
    out.save_format = decoded.save_format
    out.outer_key = decoded.outer_key
    out.psw = decoded.psw
    out.data = decoded.data
    out.field_count = len(decoded.data) if isinstance(decoded.data, dict) else 0
    out.add_step('版本号', decoded.version)
    out.add_step('内层密钥', redact(decoded.inner_key))
    if decoded.outer_key:
        out.add_step('外层密钥', redact(decoded.outer_key))


def decode_save(content: str, req: ImportOptions, out: ImportOutcome, crypto: CryptoStack) -> None:
    """解码正文并补齐两种来源共用的结果字段。"""
    outer_key = crypto.outer_keys.resolve(
        content,
        runtime=req.runtime,
        account=out.account or req.account,
        save_id=out.save_id or None,
        explicit=req.outer_key,
        mem_mode=req.mem_mode,
        device_key_context=req.device_key_context,
    )
    decoded = decode_with_hunt(
        crypto,
        content,
        runtime=req.runtime,
        outer_key=outer_key,
        inner_key=req.inner_key,
        psw=out.psw,
        mem_mode=req.mem_mode,
    )
    if out.psw:
        decoded = replace(decoded, psw=out.psw)
    apply_decoded_save(out, decoded)
    if not out.account:
        out.account = str(decoded.data.get('EncryptID') or req.account or '')
    if not out.save_id and out.account:
        out.save_id = save_id_for_account(out.account)
