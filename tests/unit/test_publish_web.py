"""网页发布用例：写注入文件、提示、打开首页。

锁住三件事：没有数据时什么都不写（不能生成空存档让人以为导入成功）；
首页不存在时只提示不崩；写不进去要抛出来不能静默。
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from guanxing.application.features.web.publish import PublishWeb
from guanxing.shared.errors import WriteFailed
from tests.support import RecordingProgress


def publisher(web_dir, sink, *, files=('index.html',), elevated=False, opened_ok=True):
    opened = []

    def launch(url):
        opened.append(url)
        return opened_ok

    def write(path, data, meta):
        return path / 'local-save.js'

    return PublishWeb(web_dir, write, lambda path: path.name in files,
                      launch, lambda: elevated, sink), opened


def test_empty_data_skips_publish(tmp_path):
    publish, opened = publisher(tmp_path, RecordingProgress())
    assert publish(None, None) is None
    assert not opened


def test_normal_publish(tmp_path):
    sink = RecordingProgress()
    publish, opened = publisher(tmp_path, sink)
    assert publish({'a': 1}, {}) == tmp_path / 'local-save.js'
    assert opened == [(tmp_path / 'index.html').as_uri()]


def test_missing_index_warns(tmp_path):
    sink = RecordingProgress()
    publish, opened = publisher(tmp_path, sink, files=())
    assert publish({'a': 1}, {}) is not None
    assert not opened
    assert any('index.html' in line for line in sink.warns)


def test_write_failure_propagates(tmp_path):
    def fail(*args):
        raise WriteFailed('写入失败')
    publish, opened = publisher(tmp_path, RecordingProgress())
    with pytest.raises(WriteFailed):
        replace(publish, write=fail)({'a': 1}, None)
    assert not opened


def test_relative_web_dir_is_resolved(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    publish, opened = publisher(Path('web'), RecordingProgress())
    publish({'a': 1}, None)
    assert opened == [(tmp_path / 'web/index.html').as_uri()]


def test_browser_failure_and_elevation_are_reported(tmp_path):
    sink = RecordingProgress()
    publish, _ = publisher(tmp_path, sink, elevated=True, opened_ok=False)
    publish({'a': 1}, None)
    assert any('管理员权限' in w for w in sink.warns)
    assert any('index.html' in w for w in sink.warns)
