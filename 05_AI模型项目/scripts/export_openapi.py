#!/usr/bin/env python3
"""
从 FastAPI 应用导出 OpenAPI 3.1 规范到 ``docs/openapi.yaml``。

用法::

    cd 05_AI模型项目
    .venv/bin/python scripts/export_openapi.py

说明：``docs/openapi.yaml`` 是入库文件，接口变更后需重新执行本脚本并提交。
"""

import json
import sys
from pathlib import Path

import yaml

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from aisspro_ai.app import app  # noqa: E402

OUTPUT = _ROOT / "docs" / "openapi.yaml"


def main() -> None:
    """导出 OpenAPI 规范文件。"""
    schema = app.openapi()
    schema["info"]["description"] = (
        "AISSPRO「AI智能选址系统」AI 评分服务。输出 0–100 综合分与 5 维分解。\n\n"
        "**SYNTHETIC DATA**：当前模型使用可复现合成数据训练，评估指标仅用于验证方法学，"
        "不可对标真实业务准确率。\n\n"
        "契约来源：`00_项目管理/03_协同看板.md` → 「接口 2｜AI 评分服务」（已冻结）。"
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# 本文件由 `python scripts/export_openapi.py` 自动生成，请勿手工编辑。\n"
        "# 接口变更后请重新执行该脚本并提交。\n"
    )
    OUTPUT.write_text(
        header + yaml.safe_dump(schema, allow_unicode=True, sort_keys=False, width=100),
        encoding="utf-8",
    )

    endpoints = sorted(schema.get("paths", {}).keys())
    print(f"OpenAPI 已导出: {OUTPUT}")
    print(f"接口清单: {endpoints}")
    print(f"JSON 长度: {len(json.dumps(schema, ensure_ascii=False))} 字符")


if __name__ == "__main__":
    main()
