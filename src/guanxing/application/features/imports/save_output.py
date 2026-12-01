"""整理导入结果并导出快照。"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from guanxing.application.services.output_layout import OutputLayout
from guanxing.domain.save.player import character_name_from_save
from guanxing.shared.errors import AppError

from ...dto import ImportOptions, ImportOutcome


def export_snapshot(
    out: ImportOutcome,
    req: ImportOptions,
    layout: OutputLayout,
    clock: Callable[[], datetime],
) -> None:
    """写出明文、元数据和报告。试运行只填充结果。"""
    if out.data is not None:
        out.nick = out.nick or character_name_from_save(out.data)

    if req.dry_run:
        out.add_step('dry-run', '不写文件')
        out.ok = True
        return

    # 输出目录只由 Settings 提供（接口层在构造 req 时填好）
    if req.out_dir is None:
        raise AppError(
            '内部错误：ImportRequest.out_dir 未设置',
            hints=['输出目录应由接口层用 settings.out_dir 填好再调用用例'],
        )
    out_dir = req.out_dir
    snapshot = layout.make_snapshot_dir(
        out_dir,
        runtime=out.runtime,
        server=out.server,
        nick=out.nick,
        override=req.name,
        moment=clock(),
    )

    written = layout.write_all(
        snapshot,
        data=out.data,
        meta=out.to_meta(),
        report_text=_build_report(out),
    )
    out.outputs = written
    out.ok = True


def _build_report(out: ImportOutcome) -> str:
    """把 outcome 渲染成导入报告正文（markdown）。"""
    lines = [
        '# 观星工具 · 导入报告',
        '',
        f'- 来源：{out.source}',
        f'- 类型：{out.kind}',
        f'- 平台：{out.runtime}',
        f'- 账号：{out.account}',
        f'- 区服：{out.server}',
        f'- 角色：{out.nick}',
        f'- 版本：{out.version}',
        f'- 字段数：{out.field_count}',
        '',
        '## 步骤',
        '',
    ]
    lines += [f'{i}. {s.label}：{s.value}' for i, s in enumerate(out.steps, 1)]
    if out.warnings:
        lines += ['', '## 警告', '']
        lines += [f'- {w}' for w in out.warnings]
    return '\n'.join(lines) + '\n'


__all__ = [
    'export_snapshot',
]
