#!/usr/bin/env python3
"""生成可复现的合成数据（fixture）。

用法
----
```bash
# 默认：写入 06_数据工程/data/fixtures/，随机种子取 .env 的 FIXTURE_RANDOM_SEED
python scripts/seed_fixtures.py

# 指定种子与输出目录
python scripts/seed_fixtures.py --seed 20261205 --output-dir /tmp/fx

# 复现性自检：重新生成到临时目录并与目标目录逐文件比对 sha256
python scripts/seed_fixtures.py --verify
```

.. important::
   本脚本产出的是 **SYNTHETIC DATA（合成数据）**，用于本迭代的联调与演示，
   绝不代表真实业务数据。所有产出文件首行均带合成数据声明。
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import get_settings  # noqa: E402
from src.fixtures.generator import generate_all, sha256_file  # noqa: E402


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    settings = get_settings()
    parser = argparse.ArgumentParser(description="生成可复现的合成数据 (SYNTHETIC DATA)")
    parser.add_argument(
        "--output-dir",
        default=str(settings.fixture_dir),
        help="输出目录（默认 data/fixtures/）",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=settings.fixture_seed,
        help=f"随机种子（默认取 FIXTURE_RANDOM_SEED={settings.fixture_seed}）",
    )
    parser.add_argument(
        "--snapshot-date",
        default=settings.fixture_snapshot_date,
        help="数据快照日期（固定值，保证可复现）",
    )
    parser.add_argument("--poi-count", type=int, default=1500, help="POI 数量")
    parser.add_argument("--rent-count", type=int, default=420, help="租金样本数量")
    parser.add_argument("--transport-count", type=int, default=160, help="交通站点数量")
    parser.add_argument("--competitor-count", type=int, default=320, help="竞品门店数量")
    parser.add_argument(
        "--verify",
        action="store_true",
        help="复现性自检：重新生成到临时目录并比对 sha256",
    )
    return parser.parse_args()


def verify(output_dir: Path, args: argparse.Namespace) -> int:
    """复现性自检：两次生成结果逐文件比对 sha256。

    Args:
        output_dir: 已生成数据的目录。
        args: 命令行参数。

    Returns:
        进程退出码（0 表示一致）。
    """
    with tempfile.TemporaryDirectory(prefix="aisspro-fx-") as tmp:
        tmp_dir = Path(tmp)
        generate_all(
            tmp_dir,
            seed=args.seed,
            snapshot_date=args.snapshot_date,
            poi_count=args.poi_count,
            rent_count=args.rent_count,
            transport_count=args.transport_count,
            competitor_count=args.competitor_count,
        )
        mismatches = []
        for path in sorted(tmp_dir.glob("*")):
            target = output_dir / path.name
            if not target.is_file():
                mismatches.append(f"{path.name}: 目标目录缺少该文件")
                continue
            if sha256_file(path) != sha256_file(target):
                mismatches.append(f"{path.name}: sha256 不一致")
    if mismatches:
        print("[FAIL] 复现性自检未通过：", file=sys.stderr)
        for item in mismatches:
            print(f"  - {item}", file=sys.stderr)
        return 1
    print(f"[OK] 复现性自检通过：{output_dir} 与重新生成结果逐字节一致 (seed={args.seed})")
    return 0


def main() -> int:
    """脚本入口。"""
    args = parse_args()
    output_dir = Path(args.output_dir)
    manifest = generate_all(
        output_dir,
        seed=args.seed,
        snapshot_date=args.snapshot_date,
        poi_count=args.poi_count,
        rent_count=args.rent_count,
        transport_count=args.transport_count,
        competitor_count=args.competitor_count,
    )
    print("[SYNTHETIC DATA] 合成数据生成完成")
    print(f"  输出目录: {output_dir}")
    print(f"  随机种子: {manifest['random_seed']}  快照日期: {manifest['snapshot_date']}")
    for name, meta in manifest["files"].items():
        print(f"  - {name}: {meta['rows']} 行, sha256={meta['sha256'][:12]}…")
    print("  标注: data_source=FIXTURE, source=FIXTURE（合成数据，非真实数据）")
    if args.verify:
        return verify(output_dir, args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
