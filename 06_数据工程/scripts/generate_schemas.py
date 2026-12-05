#!/usr/bin/env python3
"""由 ``src/schema_spec.py`` 生成 JSON Schema（``schemas/*.json``）。

用法
----
```bash
python scripts/generate_schemas.py            # 生成到 schemas/
python scripts/generate_schemas.py --check    # 只校验是否与 spec 一致（CI 用）
```

.. note::
   ``schemas/*.json`` 是 **生成物**，请勿手工编辑；改字段请改
   ``06_数据工程/src/schema_spec.py`` 后重新生成，文档（data-dictionary.md）
   与测试会同步校验，避免契约漂移。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import SCHEMA_DIR  # noqa: E402
from src.schema_spec import TABLES, Table  # noqa: E402


def build_schema(table: Table) -> Dict[str, Any]:
    """构造单表的 JSON Schema。

    Args:
        table: 表定义。

    Returns:
        JSON Schema 字典。
    """
    properties: Dict[str, Any] = {}
    required = []
    columns = []
    for item in table.fields:
        json_type = item.json_type
        properties[item.name] = {
            "type": [json_type, "null"] if item.nullable else json_type,
            "description": item.meaning,
            "x-postgres-type": item.pg_type,
            "x-unit": item.unit,
            "x-nullable": item.nullable,
            "x-source-system": item.source_system,
            "x-update-frequency": item.update_frequency,
            "x-default": item.default,
        }
        if item.enum:
            properties[item.name]["enum"] = list(item.enum)
        if item.example is not None:
            properties[item.name]["examples"] = [item.example]
        if item.note:
            properties[item.name]["x-note"] = item.note
        if not item.nullable:
            required.append(item.name)
        columns.append(
            {
                "name": item.name,
                "postgres_type": item.pg_type,
                "json_type": json_type,
                "meaning": item.meaning,
                "unit": item.unit,
                "nullable": item.nullable,
                "source_system": item.source_system,
                "update_frequency": item.update_frequency,
                "example": item.example,
                "enum": list(item.enum),
                "default": item.default,
                "note": item.note,
            }
        )

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://aisspro.local/schemas/{table.name}.schema.json",
        "title": f"AISSPRO {table.name} 数据契约",
        "description": f"{table.description}。{table.purpose}",
        "x-table": table.name,
        "x-owner": table.owner,
        "x-frozen": table.frozen,
        "x-purpose": table.purpose,
        "x-primary-key": table.primary_key,
        "x-indexes": list(table.indexes),
        "x-notes": list(table.notes),
        "x-consumers": list(table.consumers),
        "x-columns": columns,
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def render(schema: Dict[str, Any]) -> str:
    """渲染为稳定的 JSON 文本（键排序，保证可复现）。"""
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> int:
    """脚本入口。"""
    parser = argparse.ArgumentParser(description="生成 AISSPRO 数据契约 JSON Schema")
    parser.add_argument("--output-dir", default=str(SCHEMA_DIR), help="输出目录")
    parser.add_argument("--check", action="store_true", help="只校验一致性，不写文件")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    drift = []
    for table in TABLES:
        path = output_dir / f"{table.name}.schema.json"
        content = render(build_schema(table))
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                drift.append(path.name)
            continue
        path.write_text(content, encoding="utf-8")
        print(f"[OK] {path.name}（{len(table.fields)} 个字段）")

    if args.check:
        if drift:
            print(
                "[FAIL] 以下 Schema 与 spec 不一致，请重新生成:", ", ".join(drift), file=sys.stderr
            )
            return 1
        print("[OK] 全部 Schema 与 src/schema_spec.py 一致")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
