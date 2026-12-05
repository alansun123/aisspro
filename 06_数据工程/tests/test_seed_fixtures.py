"""合成数据生成器单元测试（可复现性与合成数据标注）。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.config import SYNTHETIC_DATA_TAG
from src.fixtures.generator import generate_all, sha256_file

DATASETS = (
    "pois.csv",
    "population_density.csv",
    "rent_samples.csv",
    "transport_stations.csv",
    "competitors.csv",
)


def test_generation_is_byte_identical(temp_fixture_dir: Path, tmp_path: Path) -> None:
    """同一随机种子两次生成，产出必须逐字节一致（验收标准）。"""
    first_dir = temp_fixture_dir / "run1"
    second_dir = tmp_path / "run2"
    generate_all(first_dir, seed=20261205)
    generate_all(second_dir, seed=20261205)
    for name in DATASETS:
        assert sha256_file(first_dir / name) == sha256_file(second_dir / name), name
    assert sha256_file(first_dir / "manifest.json") == sha256_file(second_dir / "manifest.json")


def test_different_seed_produces_different_data(temp_fixture_dir: Path, tmp_path: Path) -> None:
    """更换随机种子应产出不同数据（证明种子确实生效）。"""
    first_dir = temp_fixture_dir / "seed_a"
    second_dir = tmp_path / "seed_b"
    generate_all(first_dir, seed=20261205)
    generate_all(second_dir, seed=42)
    assert sha256_file(first_dir / "pois.csv") != sha256_file(second_dir / "pois.csv")


def test_fixture_files_declare_synthetic_data(temp_fixture_dir: Path) -> None:
    """每个 CSV 文件头必须标注 SYNTHETIC DATA。"""
    generate_all(temp_fixture_dir, seed=20261205)
    for name in DATASETS:
        header = (temp_fixture_dir / name).read_text(encoding="utf-8").splitlines()[0]
        assert header.startswith("#")
        assert SYNTHETIC_DATA_TAG in header


def test_fixture_rows_carry_fixture_data_source(temp_fixture_dir: Path) -> None:
    """产出数据行必须带 data_source=FIXTURE / source=FIXTURE。"""
    import csv

    generate_all(temp_fixture_dir, seed=20261205)
    for name in DATASETS:
        with (temp_fixture_dir / name).open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(line for line in handle if not line.startswith("#")))
        assert rows
        for row in rows:
            assert row["data_source"] == "FIXTURE"
            assert row["source"] == "FIXTURE"


def test_manifest_records_seed_and_hashes(temp_fixture_dir: Path) -> None:
    """manifest 记录种子、行数与各文件 sha256。"""
    manifest = generate_all(temp_fixture_dir, seed=20261205)
    assert manifest["synthetic"] is True
    assert manifest["random_seed"] == 20261205
    assert manifest["coordinate_system"] == "WGS84"
    for name in DATASETS:
        assert manifest["files"][name]["rows"] > 0
        assert manifest["files"][name]["sha256"] == sha256_file(temp_fixture_dir / name)


def test_generated_poi_coordinates_are_plausible(temp_fixture_dir: Path) -> None:
    """生成的坐标应落在合理经纬度范围内。"""
    import csv

    generate_all(temp_fixture_dir, seed=20261205)
    with (temp_fixture_dir / "pois.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(line for line in handle if not line.startswith("#")))
    for row in rows:
        lon = float(row["longitude"])
        lat = float(row["latitude"])
        assert 120.0 < lon < 123.0
        assert 30.0 < lat < 32.0


def test_repo_fixtures_match_generator_output(repo_root: Path, tmp_path: Path) -> None:
    """仓库内已提交的合成数据必须与当前生成器输出一致（防止手工改动）。"""
    repo_fixtures = repo_root / "06_数据工程" / "data" / "fixtures"
    if not (repo_fixtures / "manifest.json").is_file():
        pytest.skip("仓库内尚未生成合成数据")
    regenerated = tmp_path / "regen"
    generate_all(regenerated, seed=20261205)
    for name in DATASETS:
        expected = sha256_file(regenerated / name)
        actual = sha256_file(repo_fixtures / name)
        assert expected == actual, f"{name} 与生成器输出不一致，请重新执行 seed_fixtures.py"


def test_synthetic_readme_present(temp_fixture_dir: Path) -> None:
    """fixture 目录需带合成数据说明文件。"""
    generate_all(temp_fixture_dir, seed=20261205)
    readme = (temp_fixture_dir / "_SYNTHETIC_DATA.md").read_text(encoding="utf-8")
    assert "SYNTHETIC DATA" in readme
    manifest = json.loads((temp_fixture_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["synthetic"] is True
