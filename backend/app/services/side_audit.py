"""并发入队丢边表读轨审计。"""
from __future__ import annotations

from app.services import side as core
from app.services import side_cutover as cutover
from app.services import side_dualwrite as dual


def audit_summary() -> dict:
    return {
        "title": "并发入队丢边表审计",
        "core": core.dashboard(),
        "cutover": cutover.board(),
        "dualwrite": dual.dual_board(),
        "half": core.half_fix_display(),
    }
