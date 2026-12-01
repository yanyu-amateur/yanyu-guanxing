"""用实际 SQLite、HAR 和临时工作区验证应用入口。"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest
from tests.support import RecordingProgress

from guanxing import bootstrap
from guanxing.application.dto import CaptureProbe
from guanxing.application.features.har.reader import analyze_capture
from guanxing.application.features.imports.choices import DefaultChoices
from guanxing.domain.capture.har_model import HarModel
from guanxing.domain.crypto.xxtea import XXTEACrypto
from guanxing.domain.keys.table import KeyTable
from guanxing.domain.save.envelope import SaveEnvelope
from guanxing.infra.capture.har_reader import read_har
from guanxing.interface.cli.app import main
from guanxing.interface.cli.interactive.wizard import run_wizard
from guanxing.shared.errors import HarError


def save_fixture() -> tuple[dict, str, str]:
    plain = {'MainRole': {'Name': '测试'}, 'BaseSID': 1}
    inner = 'test-key-1234567'
    envelope = SaveEnvelope(XXTEACrypto(has_cxxtea=False), KeyTable())
    return plain, envelope.build_old(plain, '00000001', inner, 1), inner


def sample_har(path: Path) -> None:
    request = {
        'method': 'GET',
        'url': 'https://example.invalid/save',
        'httpVersion': 'HTTP/1.1',
        'cookies': [],
        'headers': [],
        'queryString': [],
        'headersSize': 0,
        'bodySize': 0,
    }
    response = {
        'status': 200,
        'statusText': 'OK',
        'httpVersion': 'HTTP/1.1',
        'headers': [],
        'cookies': [],
        'content': {},
        'redirectURL': '',
        'headersSize': 0,
        'bodySize': 0,
    }
    entry = {
        'startedDateTime': '2026-01-01T00:00:00Z',
        'time': 0,
        'request': request,
        'response': response,
    }
    path.write_text(
        json.dumps({'log': {'creator': {'name': 'test', 'version': '1'}, 'entries': [entry]}}),
        encoding='utf-8',
    )


def test_cli_to_snapshot_to_wizard_web(tmp_path: Path, monkeypatch) -> None:
    plain, content, inner = save_fixture()
    db = tmp_path / 'dat.db'
    with sqlite3.connect(db) as connection:
        connection.execute('CREATE TABLE save (id TEXT PRIMARY KEY, content TEXT, player TEXT)')
        connection.execute('INSERT INTO save VALUES (?, ?, ?)', ('1', content, '{}'))
    connection.close()
    monkeypatch.setenv('GUANXING_WORKSPACE', str(tmp_path))
    web = tmp_path / 'web'
    web.mkdir()
    (web / 'index.html').touch()
    opened = []
    monkeypatch.setattr(bootstrap, 'open_url', lambda url: opened.append(url) is None)
    assert main(['local', str(db), '--mem', 'off', '--inner-key', inner]) == 0
    progress = RecordingProgress()
    settings = bootstrap.build_settings(workspace=tmp_path)
    cases = bootstrap.build_use_cases(settings, progress)
    (snapshot,) = cases.list_snapshots()
    assert json.loads(snapshot.dat_json.read_text(encoding='utf-8')) == plain
    assert snapshot.meta['kind'] == 'local'
    assert (snapshot.directory / 'dat.report.md').is_file()
    monkeypatch.setattr('builtins.input', lambda *_: '1')
    assert run_wizard(settings, cases, progress) == 0
    assert opened == [(web / 'index.html').as_uri()]
    injected = (web / 'local-save.js').read_text(encoding='utf-8').splitlines()
    (payload,) = (
        line.split(' = ', 1)[1][:-1]
        for line in injected
        if line.startswith('window.__latestPlainSave = ')
    )
    assert json.loads(payload) == plain
    assert db.exists()


def test_registered_parser_drives_the_real_capture_route(tmp_path: Path) -> None:
    plain, content, inner = save_fixture()
    har = tmp_path / 'sample.har'
    sample_har(har)
    visited = []

    def skip(document: HarModel) -> None:
        visited.append(document)

    def parse(document: HarModel) -> CaptureProbe:
        assert document is visited[0]
        return CaptureProbe(content=content, content_source='测试格式')

    settings = bootstrap.build_settings(workspace=tmp_path)
    progress = RecordingProgress()
    cases = bootstrap.build_use_cases(settings, progress, capture_parsers=(skip, parse))
    req = replace(cases.defaults, source=har, database=tmp_path / 'must-not-open.db',
                  allow_device=True, inner_key=inner)
    outcome = cases.capture(req, DefaultChoices(progress))
    assert outcome.data == plain
    assert any(step.value == '测试格式' for step in outcome.steps)
    assert json.loads(outcome.outputs['json'].read_text(encoding='utf-8')) == plain
    assert len(visited) == 1


def test_parser_error_stops_dispatch(tmp_path: Path) -> None:
    path = tmp_path / 'test.har'
    sample_har(path)

    def invalid(_document: HarModel) -> CaptureProbe:
        raise HarError('匹配到的格式缺少正文')

    def unexpected(_document: HarModel) -> None:
        pytest.fail('解析器已识别格式并报错，不应继续尝试')

    with pytest.raises(HarError, match='缺少正文'):
        analyze_capture(path, read_har, (invalid, unexpected))
