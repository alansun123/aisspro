#!/usr/bin/env python3
"""
应用 Chief 于 2026-12-05 指派的看板落笔（00_项目管理/03_协同看板.md）。

背景
----
Chief 的群聊会话没有桌面端权限确认通道（Mini App 无 listener），write/edit/git 写操作
实测全部 Permission denied，故指派由具备该路径前缀授权的 Agent 代为落笔。
若当前会话同样没有 `00_项目管理/` 的写入授权，本脚本会无法直接写入目标文件 ——
此时可在具备该目录写权限的桌面端会话执行：

    python3 05_AI模型项目/scripts/apply_board_patch.py

特性
----
* 每条编辑都断言锚点**恰好命中一次**，命中 0 次或多次即报错退出，绝不静默改坏看板；
* **幂等**：已应用过的编辑跳过，可重复执行；
* ``--check`` 只做干跑校验并打印将要发生的行级差异，不写文件。

变更清单（7 处）
----------------
1. 一、本迭代任务看板 · V2「XGBoost/LightGBM 训练 + 评估报告」行尾 → 版本号改口径
2. 三·一 · D-004 状态 → ✅ 已修复（f32cd4d 内容 + 3c27889 标识）
3. 三·一 · D-001 状态 → ✅ 已修复（d4ddb05 版本号单一来源 + 6ddcf31 格式化）
4. 三·一 · D-002 状态 → ✅ 已修复（1d5d5ac 境外保护四向统一 + f32cd4d README 同步）
5. 三·一 · D-005 状态 → ✅ 已修复（f32cd4d 内容 + 3c27889 标识）
6. 三·一 · 新增 D-006 行（保存方案弹层被候选表格遮挡，0403b29）
7. 三、评审问题跟踪表 · 新增 16–20 五行（AI 侧风险登记）
"""

import argparse
import difflib
import sys
from pathlib import Path

#: 看板文件路径（相对仓库根）
BOARD_RELATIVE = "00_项目管理/03_协同看板.md"

#: 仓库根（脚本位于 05_AI模型项目/scripts/ 下，仓库根为其上两级）
REPO_ROOT = Path(__file__).resolve().parents[2]
BOARD_PATH = REPO_ROOT / BOARD_RELATIVE

#: （旧文本, 新文本, 说明）
EDITS = [
    (
        "| V2 | AI | XGBoost/LightGBM 训练 + 评估报告（实测指标） | AIEngineer | ✅ 已交付 "
        "| `xgboost-loc-v1`，seed 42 / 3000 样本，标注 SYNTHETIC DATA |",
        "| V2 | AI | XGBoost/LightGBM 训练 + 评估报告（实测指标） | AIEngineer | ✅ 已交付 "
        "| `xgb-loc-v1`（单一来源 `config.MODEL_VERSION`；模型二进制不入库，"
        "由 `python models/train.py` 一条命令再生），seed 42 / 3000 样本，标注 SYNTHETIC DATA |",
        "一、任务看板 · V2 行尾版本号口径",
    ),
    (
        "CI 与生产 compose 一律 false | 🔄 修复中（A1 已接单） |",
        "CI 与生产 compose 一律 false | ✅ 已修复（f32cd4d 内容 + 3c27889 标识：前端改发 "
        "`username`） |",
        "三·一 · D-004 状态",
    ),
    (
        "改后须重跑训练与评估并更新 `reports/evaluation.md` | 🔄 修复中（A3 已接单） |",
        "改后须重跑训练与评估并更新 `reports/evaluation.md` | ✅ 已修复（d4ddb05 版本号单一来源 "
        "+ 6ddcf31 格式化；metadata/metrics/health/score 四处已统一为 xgb-loc-v1，"
        "重训后 metrics.json 与格式化前逐字节一致） |",
        "三·一 · D-001 状态",
    ),
    (
        "补一条境外坐标单测 | 🔄 修复中（A4 已接单） |",
        "补一条境外坐标单测 | ✅ 已修复（1d5d5ac 境外保护四向统一 + f32cd4d README 同步） |",
        "三·一 · D-002 状态",
    ),
    (
        "A5 补一条顺序断言 | 🔄 修复中（A1 已接单） |",
        "A5 补一条顺序断言 | ✅ 已修复（f32cd4d 内容 + 3c27889 标识：渲染顺序已对齐冻结契约） |",
        "三·一 · D-005 状态",
    ),
    (
        "| 🔵 已裁决，待 @Backend 实现 |\n",
        "| 🔵 已裁决，待 @Backend 实现 |\n"
        "| D-006 | 保存方案弹层被候选表格遮挡：兼容容器 `.el-dialog__wrapper` 命中 Element Plus "
        "遗留 `position: fixed`，**创建层叠上下文**把 `.el-overlay`（z-index 2006）困在容器内，"
        "候选表格单元格（`position: relative; z-index: 1`）反盖模态框，「保存」按钮点不到"
        "（Cypress 的 `.el-dialog__footer button` 点击同样被拦截） | 一般 | Frontend "
        "| 弹层容器复位为 `position: static`（scoped CSS，注释说明原因勿删）；"
        "后续可把选择器升级为 EP 2.x 真实类名 `.el-overlay` | ✅ 已修复（0403b29），"
        "待 @A5 补视觉回归断言 |\n",
        "三·一 · 新增 D-006 行",
    ),
    (
        "| 9 | 引入消息队列 | 中 | DevOps + Backend | 延后 | ⏸ 切片走同步调用，预留 MQ 接口 |\n",
        "| 9 | 引入消息队列 | 中 | DevOps + Backend | 延后 | ⏸ 切片走同步调用，预留 MQ 接口 |\n"
        "| 16 | AI 服务对外暴露接口的鉴权 / 限流 / 防刷 | 中 | DevOps（网关层） | V6 "
        "| ⏸ **本期不实现**：由 API 网关统一承担，与 D-003 裁决细则⑤「AI 服务为服务间调用，"
        "不引入用户角色」一致；登记在案，**不视为漏项** |\n"
        "| 17 | AI 模型指标基于合成数据，**不可用于甲方验收承诺** | **高** | 产品负责人 + AIEngineer "
        "| D4 | 🔄 阻塞：甲方真实业务数据未提供（合同 7.2 条），交付前必须重训重评 |\n"
        "| 18 | `rent` 维度 R²=0.6584 明显低于其余维度（0.79–0.92） | 中 | AIEngineer | V2 "
        "| 🔄 合成数据下该维度的信号设计与噪声比例使然；真实数据到位后**必须重估**当前阈值 |\n"
        "| 19 | `risk_level` 阈值为经验值（low 70 / high 50、P 0.65 / 0.35） | 中 "
        "| AIEngineer + 产品负责人 | V2 | 🔄 阈值基于默认权重下的得分分布，权重被大幅改动时"
        "业务含义需重新确认；已在 `reports/evaluation.md` 标注 |\n"
        "| 20 | AI 服务无模型漂移与数据分布监控 | 低 | DevOps + AIEngineer | V6 "
        "| ⬜ 未实现，需在 V6 补模型版本与数据分布监控 |\n",
        "三、评审问题跟踪表 · 新增 16–20 行",
    ),
]


def apply_edits(text: str) -> tuple:
    """应用全部编辑。

    Args:
        text: 看板原文。

    Returns:
        (新文本, [每条编辑的处理说明])。
    """
    notes = []
    for old, new, label in EDITS:
        # 幂等判定必须先查「新文本是否已存在」：
        # 插入型编辑的锚点（如 D-003 行尾）在应用后依然存在，
        # 若先数锚点命中次数会重复插入同一批行。
        if new in text:
            notes.append(f"幂等跳过（已应用）：{label}")
            continue
        count = text.count(old)
        if count == 0:
            raise SystemExit(f"锚点未命中，拒绝改写：{label}\n  片段：{old[:70]}...")
        if count > 1:
            raise SystemExit(f"锚点命中 {count} 次（非唯一），拒绝改写：{label}")
        text = text.replace(old, new, 1)
        notes.append(f"已应用：{label}")
    return text, notes


def main() -> int:
    """命令行入口。

    Returns:
        进程退出码。
    """
    parser = argparse.ArgumentParser(description="应用 Chief 指派的看板落笔")
    parser.add_argument("--check", action="store_true", help="只干跑校验并打印差异，不写文件")
    parser.add_argument("--target", type=Path, default=None, help="指定看板路径（默认取仓库内路径）")
    args = parser.parse_args()

    board = args.target or BOARD_PATH
    if not board.exists():
        print(f"看板文件不存在：{board}")
        return 1

    original = board.read_text(encoding="utf-8")
    try:
        updated, notes = apply_edits(original)
    except SystemExit as exc:
        print(f"✗ {exc}")
        return 1

    for note in notes:
        print(f"  {note}")

    if updated == original:
        print("看板无需变更（全部编辑已应用过）")
        return 0

    diff = list(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=str(board),
            tofile=str(board),
            n=0,
        )
    )
    if args.check:
        print(f"--- 干跑：将发生 {sum(1 for d in diff if d.startswith('+') and not d.startswith('+++'))} 行新增、"
              f"{sum(1 for d in diff if d.startswith('-') and not d.startswith('---'))} 行删除 ---")
        print("".join(diff))
        return 0

    board.write_text(updated, encoding="utf-8")
    print(f"✓ 看板已更新：{board}")
    print("".join(diff))
    return 0


if __name__ == "__main__":
    sys.exit(main())
