#!/usr/bin/env python3
"""执行数据质量校验并生成质量报告（US-016）。

用法
----
```bash
# 对合成数据执行全量质量检查
python scripts/run_quality_checks.py

# 指定 fixture 目录与报告输出目录
python scripts/run_quality_checks.py --fixtures-dir data/fixtures --output-dir data/quality
```

退出码：0 表示全部 HIGH 级规则通过；1 表示存在 HIGH 级问题（阻断发布）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import get_settings  # noqa: E402
from src.quality.datasets import build_reports  # noqa: E402


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    settings = get_settings()
    parser = argparse.ArgumentParser(description="数据质量校验（US-016）")
    parser.add_argument("--fixtures-dir", default=str(settings.fixture_dir), help="fixture 目录")
    parser.add_argument(
        "--output-dir",
        default=str(settings.data_dir / "quality"),
        help="质量报告输出目录",
    )
    return parser.parse_args()


def main() -> int:
    """脚本入口。"""
    args = parse_args()
    fixtures_dir = Path(args.fixtures_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    reports = build_reports(fixtures_dir)
    failed = False
    for report in reports:
        status = "PASS" if report.passed else "FAIL"
        print(f"[{status}] {report.dataset}: 得分 {report.score}%  规则 {len(report.results)} 条")
        for result in report.failures():
            print(f"    - {result.rule_id} {result.name}: {result.message}")
        failed = failed or not report.passed

    markdown = "\n\n".join(report.to_markdown() for report in reports)
    (output_dir / "quality_report.md").write_text(markdown, encoding="utf-8")
    (output_dir / "quality_report.json").write_text(
        json.dumps(
            {
                "datasets": [report.to_dict() for report in reports],
                "all_passed": not failed,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n报告已输出: {output_dir / 'quality_report.md'}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
