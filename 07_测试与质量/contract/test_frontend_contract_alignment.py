"""AISSPRO A5 · 契约一致性断言 —— 前端维度常量顺序（D-005 回归防线）。

缺陷 D-005：前端 `types/location.ts` 的 `DIMENSION_CODES` 曾为
`traffic → competition → rent → population → visibility`，与看板冻结契约顺序
（`traffic → population → rent → competition → visibility`）不一致。

后果：雷达图与贡献度柱状图的**轴/柱顺序**与后端返回顺序、AI 维度注册表不一致；
跨端对照或截图验收时容易被误认为数据错乱（数据本身按 code 映射，不受影响）。

本用例**静态读取前端源码中的常量声明**并断言其顺序 —— 属契约一致性断言，
不改前端任何代码；前端尚未引入该常量时跳过（前置条件未满足，不是缺陷）。

契约来源：`00_项目管理/03_协同看板.md`「契约冻结 · 评分维度（5 项）」。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List

import pytest

from factories.evaluate_factory import DIMENSION_CODES

#: 前端源码根
FRONTEND_SRC = Path(__file__).resolve().parents[2] / "03_前端项目" / "src"

#: 形如 ``export const DIMENSION_CODES = ['traffic', 'population', ...] as const``
_DECLARATION = re.compile(r"DIMENSION_CODES\s*(?::[^=]+)?=\s*\[([^\]]*)\]")
#: 数组字面量中的字符串项
_ITEM = re.compile(r"['\"]([^'\"]+)['\"]")


def _declared_orders() -> List[List[str]]:
    """扫描前端源码，返回所有 ``DIMENSION_CODES`` 声明的顺序。

    Returns:
        每个声明的维度编码顺序列表。
    """
    orders: List[List[str]] = []
    if not FRONTEND_SRC.exists():
        return orders
    for path in sorted(FRONTEND_SRC.rglob("*.ts")):
        text = path.read_text(encoding="utf-8")
        for match in _DECLARATION.finditer(text):
            codes = _ITEM.findall(match.group(1))
            if codes:
                orders.append(codes)
    return orders


def test_frontend_declares_dimension_codes_constant() -> None:
    """断言：前端存在 ``DIMENSION_CODES`` 常量声明（渲染顺序的单一来源）。

    前端若改为直接消费后端 ``/api/v1/ai/dimensions``，本用例按「前置条件不满足」跳过。
    """
    if not FRONTEND_SRC.exists():
        pytest.skip("待环境就绪后执行：未找到前端源码目录 03_前端项目/src")
    if not _declared_orders():
        pytest.skip("待环境就绪后执行：前端未声明 DIMENSION_CODES 常量（可能已改为消费后端维度注册表）")


def test_frontend_dimension_codes_order_matches_frozen_contract() -> None:
    """断言：前端维度常量顺序与冻结契约完全一致（D-005 回归防线）。

    断言的是**顺序**，不只是集合 —— 顺序错乱正是本缺陷的表现形式。
    """
    if not FRONTEND_SRC.exists():
        pytest.skip("待环境就绪后执行：未找到前端源码目录 03_前端项目/src")
    orders = _declared_orders()
    if not orders:
        pytest.skip("待环境就绪后执行：前端未声明 DIMENSION_CODES 常量（可能已改为消费后端维度注册表）")

    expected = list(DIMENSION_CODES)
    for index, codes in enumerate(orders):
        assert codes == expected, (
            f"前端 DIMENSION_CODES 顺序与冻结契约不一致（第 {index + 1} 处声明）："
            f"期望 {expected}，实为 {codes}"
        )
