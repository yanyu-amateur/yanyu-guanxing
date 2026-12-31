"""从设备偏好中恢复派生外层密钥所需的候选。"""
from __future__ import annotations

import base64
import hashlib
import json

from guanxing.application.services.device_outer_key import outer_key_candidates
from guanxing.domain.keys.outer import derive_outer_key

CORE = '12345678901'
DEVICE = '0123456789abcdef'


def _preferences(extra: str = '') -> str:
    records = base64.b64encode(json.dumps([{'id': CORE}]).encode()).decode()
    return (
        '<map><string name="yanyucache">0123456789abcdef</string>'
        f'<string name="myuseserver">{records}</string>{extra}</map>'
    )


def test_reads_device_and_core_from_preferences() -> None:
    assert outer_key_candidates(_preferences()) == [derive_outer_key(CORE, DEVICE)]


def test_matches_core_in_readable_text_against_save_identity() -> None:
    encoded_core = base64.b64encode(f'LOGINID={CORE}'.encode()).decode()
    expected_id = hashlib.md5(CORE.encode()).hexdigest()

    assert outer_key_candidates(
        '<string name="yanyucache">0123456789abcdef</string>'
        f'<string>{encoded_core}</string>',
        save_id=expected_id,
    ) == [derive_outer_key(CORE, DEVICE)]


def test_missing_device_value_has_no_candidates() -> None:
    assert outer_key_candidates('<map><string name="myuseserver">x</string></map>') == []
