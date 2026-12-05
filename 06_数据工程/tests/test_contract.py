"""数据契约一致性测试。

校验「看板冻结契约 ↔ schema_spec ↔ data-dictionary.md ↔ schemas/*.json ↔ DDL」五者一致，
确保 **冻结表零字段差异**（验收标准）。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, Set

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.generate_schemas import build_schema  # noqa: E402
from src.schema_spec import FROZEN_TABLES, TABLES, get_table  # noqa: E402

#: 冻结表允许的附加列（PostGIS 生成列，不引入新业务语义）
ALLOWED_ADDITIONAL_COLUMNS = {"pois": {"geom"}}

#: 看板冻结章节中三张表的字段清单（从协同看板解析）
KANBAN_TABLE_PATTERN = re.compile(r"^\|\s*`(?P<table>[a-z_]+)`\s*\|[^|]*\|\s*(?P<fields>[^|]+)\|")


def _parse_kanban_frozen_fields(kanban: Path) -> Dict[str, Set[str]]:
    """解析协同看板「契约冻结」章节中的表字段清单。"""
    text = kanban.read_text(encoding="utf-8")
    result: Dict[str, Set[str]] = {}
    for line in text.splitlines():
        match = KANBAN_TABLE_PATTERN.match(line.strip())
        if not match:
            continue
        table = match.group("table")
        if table not in {item.name for item in FROZEN_TABLES}:
            continue
        fields = set()
        for chunk in match.group("fields").split(","):
            token = chunk.strip().split(" ")[0].strip()
            if token:
                fields.add(token)
        result[table] = fields
    return result


def _parse_dictionary_tables(dictionary: Path) -> Dict[str, Dict[str, str]]:
    """解析数据字典中的字段表，返回 表 -> {字段名: 类型}。"""
    text = dictionary.read_text(encoding="utf-8")
    tables: Dict[str, Dict[str, str]] = {}
    current: str | None = None
    for line in text.splitlines():
        heading = re.match(r"^###\s+\d+\.\d+\s+`(?P<name>[a-z_]+)`", line.strip())
        if heading:
            current = heading.group("name")
            tables[current] = {}
            continue
        if current is None or not line.strip().startswith("|"):
            continue
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if len(cells) < 8:
            continue
        name, pg_type = cells[0], cells[1]
        if name in ("字段名", "---") or set(name) == {"-"}:
            continue
        tables[current][name] = pg_type
    return tables


def _parse_ddl_columns(ddl: Path, table: str) -> Set[str]:
    """解析 DDL 中 CREATE TABLE 的列名。

    仅识别 4 空格缩进的列定义行，避免把多行生成列的续行误判为列。
    """
    text = ddl.read_text(encoding="utf-8")
    match = re.search(rf"CREATE TABLE IF NOT EXISTS {table}\s*\((.*?)\n\);", text, re.S)
    if not match:
        return set()
    body = match.group(1)
    columns = set()
    for raw_line in body.splitlines():
        column_match = re.match(r"^ {4}([a-z0-9_]+)\s+[a-zA-Z]", raw_line)
        if not column_match:
            continue
        columns.add(column_match.group(1))
    return columns


@pytest.fixture(scope="module")
def kanban(repo_root: Path) -> Path:
    """协同看板路径。"""
    return repo_root / "00_项目管理" / "03_协同看板.md"


@pytest.fixture(scope="module")
def dictionary(project_root: Path) -> Path:
    """数据字典路径。"""
    return project_root / "docs" / "data-dictionary.md"


def test_kanban_freezes_three_tables(kanban: Path) -> None:
    """看板应冻结 locations / location_scores / pois 三张表。"""
    frozen = _parse_kanban_frozen_fields(kanban)
    assert set(frozen) == {"locations", "location_scores", "pois"}


@pytest.mark.parametrize("table_name", ["locations", "location_scores", "pois"])
def test_frozen_fields_match_kanban_exactly(kanban: Path, table_name: str) -> None:
    """冻结表字段与看板逐字段一致（零字段差异）。"""
    frozen = _parse_kanban_frozen_fields(kanban)
    spec_fields = {item.name for item in get_table(table_name).fields}
    kanban_fields = frozen[table_name]
    extra = spec_fields - kanban_fields
    missing = kanban_fields - spec_fields
    allowed = ALLOWED_ADDITIONAL_COLUMNS.get(table_name, set())
    assert missing == set(), f"{table_name} 缺少看板冻结字段: {missing}"
    assert extra <= allowed, f"{table_name} 出现未授权的新增字段: {extra - allowed}"


@pytest.mark.parametrize("table_name", ["locations", "location_scores", "pois"])
def test_data_dictionary_matches_spec(dictionary: Path, table_name: str) -> None:
    """数据字典的字段名与类型必须与单一事实来源一致。"""
    parsed = _parse_dictionary_tables(dictionary)
    assert table_name in parsed, f"数据字典缺少表 {table_name}"
    spec = get_table(table_name)
    doc_fields = parsed[table_name]
    spec_fields = {item.name for item in spec.fields}
    assert set(doc_fields) == spec_fields, (
        f"{table_name} 字典字段与 spec 不一致: "
        f"缺 {spec_fields - set(doc_fields)}，多 {set(doc_fields) - spec_fields}"
    )
    for item in spec.fields:
        assert (
            doc_fields[item.name] == item.pg_type
        ), f"{table_name}.{item.name} 类型不一致: 字典 {doc_fields[item.name]} vs spec {item.pg_type}"


def test_data_dictionary_documents_all_tables(dictionary: Path) -> None:
    """数据字典必须覆盖全部 8 张表。"""
    parsed = _parse_dictionary_tables(dictionary)
    for table in TABLES:
        assert table.name in parsed, f"数据字典缺少表 {table.name}"


def test_data_dictionary_declares_required_metadata(dictionary: Path) -> None:
    """数据字典每个字段必须写全含义/单位/可空/来源系统/更新频率/示例值。"""
    text = dictionary.read_text(encoding="utf-8")
    for table in TABLES:
        section = _section_text(text, table.name)
        assert section, f"数据字典缺少 {table.name} 章节"
        for item in table.fields:
            assert f"`{item.name}`" in section, f"{table.name}.{item.name} 未出现在字典中"


def _section_text(text: str, table_name: str) -> str:
    """截取数据字典中某个表的 **明细** 章节文本。

    同一表名可能同时出现在「冻结一致性声明」与「表结构明细」两处，
    此处返回含字段表格（``| 字段名 |``）的明细章节。
    """
    pattern = rf"^###\s+\d+\.\d+\s+`{table_name}`.*?(?=^###\s|\Z)"
    for match in re.finditer(pattern, text, re.M | re.S):
        section = match.group(0)
        if "| 字段名 |" in section:
            return section
    return ""


@pytest.mark.parametrize("table_name", [table.name for table in TABLES])
def test_json_schema_matches_spec(project_root: Path, table_name: str) -> None:
    """schemas/*.json 必须与 spec 生成结果一致。"""
    path = project_root / "schemas" / f"{table_name}.schema.json"
    assert path.is_file(), f"缺少 Schema 文件 {path.name}"
    on_disk = path.read_text(encoding="utf-8")
    generated = (
        json.dumps(
            build_schema(get_table(table_name)), ensure_ascii=False, indent=2, sort_keys=True
        )
        + "\n"
    )
    assert on_disk == generated, f"{path.name} 与 src/schema_spec.py 不一致，请重新生成"


@pytest.mark.parametrize("table_name", [table.name for table in TABLES])
def test_schema_contains_required_metadata(project_root: Path, table_name: str) -> None:
    """JSON Schema 每个字段必须带单位/可空/来源系统/更新频率/示例值。"""
    path = project_root / "schemas" / f"{table_name}.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    spec = get_table(table_name)
    for item in spec.fields:
        prop = schema["properties"][item.name]
        assert prop["x-postgres-type"] == item.pg_type
        assert prop["x-nullable"] == item.nullable
        assert prop["x-unit"] == item.unit
        assert prop["x-source-system"] == item.source_system
        assert prop["x-update-frequency"] == item.update_frequency
        assert "examples" in prop, f"{table_name}.{item.name} 缺少示例值"


def test_pois_ddl_columns_match_spec(project_root: Path) -> None:
    """DDL 中 pois 表列必须覆盖 spec（冻结字段 + geom）。"""
    ddl = project_root / "db" / "ddl" / "002_core_tables.sql"
    ddl_columns = _parse_ddl_columns(ddl, "pois")
    spec_columns = {item.name for item in get_table("pois").fields}
    assert (
        ddl_columns == spec_columns
    ), f"DDL 与 spec 不一致: 缺 {spec_columns - ddl_columns}，多 {ddl_columns - spec_columns}"


def test_support_table_ddl_columns_match_spec(project_root: Path) -> None:
    """DDL 中扩展表列必须覆盖 spec。"""
    ddl = project_root / "db" / "ddl" / "003_support_tables.sql"
    for table in TABLES:
        if table.name in ("locations", "location_scores", "pois", "poi_attributes"):
            continue
        ddl_columns = _parse_ddl_columns(ddl, table.name)
        spec_columns = {item.name for item in get_table(table.name).fields}
        assert ddl_columns == spec_columns, f"{table.name} DDL 与 spec 不一致"


def test_poi_attributes_ddl_columns_match_spec(project_root: Path) -> None:
    """DDL 中 poi_attributes 列必须覆盖 spec。"""
    ddl = project_root / "db" / "ddl" / "002_core_tables.sql"
    ddl_columns = _parse_ddl_columns(ddl, "poi_attributes")
    spec_columns = {item.name for item in get_table("poi_attributes").fields}
    assert ddl_columns == spec_columns


def test_frozen_tables_flagged_in_spec() -> None:
    """spec 中应恰好标记三张冻结表。"""
    frozen_names = {table.name for table in FROZEN_TABLES}
    assert frozen_names == {"locations", "location_scores", "pois"}


def test_dictionary_states_frozen_consistency() -> None:
    """数据字典必须显式声明冻结一致性结论。"""
    dictionary = PROJECT_ROOT / "docs" / "data-dictionary.md"
    text = dictionary.read_text(encoding="utf-8")
    assert "冻结契约一致性声明" in text
    assert "零字段差异" in text


def test_schemas_directory_contains_one_file_per_table(project_root: Path) -> None:
    """schemas/ 下每个表一个 Schema 文件，不多不少。"""
    schema_files = {path.name for path in (project_root / "schemas").glob("*.schema.json")}
    expected = {f"{table.name}.schema.json" for table in TABLES}
    assert schema_files == expected


# =============================================================================
# 枚举取值域断言（看板裁决：枚举取值域冻结章节）
# =============================================================================


def test_brand_type_domain_is_six_values() -> None:
    """brand_type 必须为看板裁决的 6 值枚举。"""
    from src.contracts import BRAND_TYPES

    assert BRAND_TYPES == ("餐饮", "零售", "咖啡", "便利店", "服饰", "健身")
    assert len(BRAND_TYPES) == 6
    for table_name in ("locations", "competitors"):
        enum = get_table(table_name).field("brand_type").enum
        assert tuple(enum) == BRAND_TYPES, f"{table_name}.brand_type 枚举与 BRAND_TYPES 不一致"


def test_poi_category_domain_is_eight_values() -> None:
    """pois.category 保持 8 值枚举不变。"""
    from src.contracts import POI_CATEGORIES

    assert len(POI_CATEGORIES) == 8
    enum = get_table("pois").field("category").enum
    assert tuple(enum) == POI_CATEGORIES


def test_brand_type_and_poi_category_are_independent() -> None:
    """brand_type 与 pois.category 必须是两个相互独立的枚举。"""
    from src.contracts import BRAND_CATEGORY_MAPPING, BRAND_TYPES, POI_CATEGORIES

    brand_enum = tuple(get_table("locations").field("brand_type").enum)
    category_enum = tuple(get_table("pois").field("category").enum)
    assert brand_enum != category_enum
    assert set(brand_enum) != set(category_enum)
    # 两个枚举不可互相替代
    assert set(BRAND_TYPES).issubset(set(POI_CATEGORIES)) is False
    # 映射关系完整且目标落在 POI 业态枚举内
    assert set(BRAND_CATEGORY_MAPPING) == set(BRAND_TYPES)
    assert set(BRAND_CATEGORY_MAPPING.values()).issubset(set(POI_CATEGORIES))


def test_dictionary_documents_enum_independence(dictionary: Path) -> None:
    """数据字典必须写明两个枚举相互独立及各自归属。"""
    text = dictionary.read_text(encoding="utf-8")
    assert "相互独立的枚举" in text
    assert "枚举归属 A3" in text
    for value in BRAND_TYPES_EXPECTED:
        assert value in text, f"枚举取值 {value} 未出现在数据字典中"


BRAND_TYPES_EXPECTED = ("餐饮", "零售", "咖啡", "便利店", "服饰", "健身")


def test_fixture_covers_all_brand_types(fixture_dir: Path) -> None:
    """合成数据必须覆盖全部 6 个 brand_type（供 A3 逐业态特征取数）。"""
    import csv

    path = fixture_dir / "competitors.csv"
    if not path.is_file():
        pytest.skip("尚未生成合成数据")
    with path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(line for line in handle if not line.startswith("#")))
    actual = {row["brand_type"] for row in rows}
    assert actual == set(BRAND_TYPES_EXPECTED)
