#!/usr/bin/env python3
"""将合成数据写入 PostGIS。

用法
----
```bash
# 导出连接串（示例，密码来自 .env，不写入仓库）
export DATABASE_URL="postgresql://aisspro:dev_only_change_me@localhost:5432/aisspro"

# 建表（DDL 幂等）+ 全量导入 + 行数核对
python scripts/load_to_postgis.py --apply-ddl

# 仅导入（表已存在）
python scripts/load_to_postgis.py

# 半径查询自检
python scripts/load_to_postgis.py --check-radius 121.4737 31.2304 --radius 500
```

.. important::
   本脚本写入的是 **SYNTHETIC DATA（合成数据）**，入库后 ``pois.source='FIXTURE'``，
   接口响应中的 ``data_source`` 必须为 ``FIXTURE``，不得对外表述为真实数据。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import get_settings  # noqa: E402
from src.storage.postgis import PostgisError, PostgisLoader  # noqa: E402


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    settings = get_settings()
    parser = argparse.ArgumentParser(description="将合成数据 (SYNTHETIC DATA) 导入 PostGIS")
    parser.add_argument("--dsn", default=settings.database_url, help="PostgreSQL 连接串")
    parser.add_argument("--schema", default=settings.postgis_schema, help="目标 schema")
    parser.add_argument("--fixtures-dir", default=str(settings.fixture_dir), help="fixture 目录")
    parser.add_argument("--ddl-dir", default=str(settings.ddl_dir), help="DDL 目录")
    parser.add_argument("--apply-ddl", action="store_true", help="执行 DDL（幂等）")
    parser.add_argument(
        "--check-radius",
        nargs=2,
        metavar=("LONGITUDE", "LATITUDE"),
        help="导入后执行半径查询自检",
    )
    parser.add_argument("--radius", type=float, default=500, help="自检半径（米），默认 500")
    return parser.parse_args()


def main() -> int:
    """脚本入口。"""
    args = parse_args()
    loader = PostgisLoader(dsn=args.dsn, schema=args.schema)
    try:
        with loader:
            if args.apply_ddl:
                executed = loader.apply_ddl(Path(args.ddl_dir))
                print(f"[DDL] 已执行: {', '.join(executed)}")
            stats = loader.load_fixtures(Path(args.fixtures_dir))
            print("[IMPORT] 合成数据导入完成（data_source=FIXTURE）")
            for table, count in stats.items():
                print(f"  - {table}: {count} 行")
            print("[VERIFY] 表行数:")
            for table, count in loader.count_rows().items():
                print(f"  - {table}: {count}")
            if args.check_radius:
                longitude, latitude = float(args.check_radius[0]), float(args.check_radius[1])
                rows = loader.pois_within_radius(longitude, latitude, args.radius)
                print(f"[CHECK] {args.radius:.0f}m 半径内 POI {len(rows)} 条，前 5 条:")
                for row in rows[:5]:
                    print(
                        f"  - {row['name']} | {row['category']} | "
                        f"{row['distance_m']:.1f}m | data_source={row['data_source']}"
                    )
    except PostgisError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
