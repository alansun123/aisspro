"""AISSPRO A5 · 数据一致性断言（看板「表结构归属与建表路径」裁决）。

断言要点（逐条对应 QA 职责说明）：
1. **类型一致性** —— ``is_deleted`` 为 ``boolean``、``created_at``/``updated_at`` 为 ``timestamptz``、
   ``id`` 为 ``bigint GENERATED ALWAYS AS IDENTITY``、``pois.geom`` 为 ``geography(Point,4326)``；
2. **幂等性** —— Flyway 全量迁移重跑一次应成功；
3. **触发器** —— ``updated_at`` 在 ``pois`` / ``locations`` / ``location_scores`` 上均生效；
4. **空间索引** —— GiST 索引存在且半径查询走索引（500m / 1km / 3km）；
5. **数据来源标记** —— ``pois.source`` 取值域为 AMAP/BAIDU/NBS/FIXTURE；
6. **枚举一致** —— ``pois.category`` / ``locations.brand_type`` / ``location_scores.risk_level``
   与 A4 ``src/contracts.py`` 一致，且两个业态枚举相互独立。

数据库中的表**只经 Flyway 一条路径创建**（A4 的数据层 DDL 以 ``V1__baseline_data_layer.sql``
原样 vendored 进 Flyway），因此本套用例在隔离库中用 Flyway 建表后再断言。
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

import pytest

from factories.db_factory import insert_locations, insert_pois, location_row, poi_row

pytestmark = [pytest.mark.contract, pytest.mark.requires_docker]

#: 看板冻结的三张表
FROZEN_TABLES = ("pois", "locations", "location_scores")

#: A4 的 5 张扩展支撑表（5 维评分特征的必要数据来源）
SUPPORT_TABLES = (
    "poi_attributes",
    "population_density",
    "rent_samples",
    "transport_stations",
    "competitors",
)


def _columns(conn, table: str) -> Dict[str, Dict[str, Any]]:
    """读取表列信息。

    Args:
        conn: 数据库连接。
        table: 表名。

    Returns:
        ``列名 → 列元信息`` 字典。
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT column_name, data_type, udt_name, is_nullable, is_identity,
                   column_default, character_maximum_length, numeric_precision,
                   numeric_scale, format_type(a.atttypid, a.atttypmod)
            FROM information_schema.columns c
            JOIN pg_attribute a
              ON a.attname = c.column_name
             AND a.attrelid = (c.table_schema || '.' || c.table_name)::regclass
            WHERE c.table_schema = 'public' AND c.table_name = %s
            ORDER BY c.ordinal_position
            """,
            (table,),
        )
        return {
            row[0]: {
                "data_type": row[1],
                "udt_name": row[2],
                "nullable": row[3],
                "is_identity": row[4],
                "default": row[5],
                "max_length": row[6],
                "numeric_precision": row[7],
                "numeric_scale": row[8],
                "full_type": row[9],
            }
            for row in cur.fetchall()
        }


def _tables(conn) -> List[str]:
    """列出 public schema 下的业务表。"""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            ORDER BY table_name
            """
        )
        return [row[0] for row in cur.fetchall()]


# ---------------------------------------------------------------------------
# 1. 单一建表路径
# ---------------------------------------------------------------------------
def test_flyway_creates_all_tables_via_single_path(db_conn) -> None:
    """断言：Flyway 一次迁移即建齐全部表（数据层 + 业务表），无第二条建表路径。

    Args:
        db_conn: 隔离测试库连接。
    """
    tables = _tables(db_conn)
    for table in FROZEN_TABLES + SUPPORT_TABLES:
        assert table in tables, f"表 {table} 未由 Flyway 创建；现有表：{tables}"


def test_flyway_history_records_all_three_migrations(db_conn) -> None:
    """断言：flyway_schema_history 记录 V1/V2/V3 三条成功迁移。

    Args:
        db_conn: 隔离测试库连接。
    """
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT version, description, success FROM flyway_schema_history ORDER BY installed_rank"
        )
        history = cur.fetchall()
    versions = [row[0] for row in history]
    assert versions == ["1", "2", "3"], f"迁移历史异常：{history}"
    assert all(row[2] for row in history), f"存在失败的迁移：{history}"


# ---------------------------------------------------------------------------
# 2. 幂等性
# ---------------------------------------------------------------------------
def test_flyway_migrate_rerun_is_idempotent(flyway_migrator) -> None:
    """断言：Flyway 全量迁移重跑一次成功，且不重复建表、不重复建触发器报错。

    Args:
        flyway_migrator: Flyway 调用器。
    """
    result = flyway_migrator["migrate"]()
    assert result.returncode == 0, f"Flyway 重跑失败：\n{result.stdout}\n{result.stderr}"
    assert "No migration necessary" in result.stdout or "up to date" in result.stdout, (
        f"重跑未处于已最新状态：\n{result.stdout}"
    )


def test_flyway_validate_passes(flyway_migrator) -> None:
    """断言：Flyway validate 通过（脚本 checksum 与数据库一致）。

    Args:
        flyway_migrator: Flyway 调用器。
    """
    result = flyway_migrator["validate"]()
    assert result.returncode == 0, f"Flyway validate 失败：\n{result.stdout}\n{result.stderr}"


def test_raw_ddl_replay_is_idempotent(db_conn, migrations_dir) -> None:
    """断言：迁移脚本本身幂等 —— 原样重放 V1/V2/V3 不报错。

    这是「脚本幂等、可重复执行」这一约定的直接检验：即便绕过 Flyway 记账，
    重复执行也不应产生重复建表或重复建触发器错误。

    Args:
        db_conn: 隔离测试库连接。
        migrations_dir: Flyway 迁移目录。
    """
    import psycopg2

    for script in sorted(migrations_dir.glob("V*__*.sql")):
        with db_conn.cursor() as cur:
            cur.execute(script.read_text(encoding="utf-8"))
    db_conn.commit()

    # 重放后表数量不应增加
    before = len(_tables(db_conn))
    for script in sorted(migrations_dir.glob("V*__*.sql")):
        with db_conn.cursor() as cur:
            cur.execute(script.read_text(encoding="utf-8"))
    db_conn.commit()
    assert len(_tables(db_conn)) == before


# ---------------------------------------------------------------------------
# 3. 类型一致性
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("table", FROZEN_TABLES)
def test_is_deleted_is_boolean_not_tinyint(db_conn, table: str) -> None:
    """断言：``is_deleted`` 为 boolean（Chief 类型裁决，非 MySQL 风格 TINYINT）。

    Args:
        db_conn: 隔离测试库连接。
        table: 表名。
    """
    column = _columns(db_conn, table)["is_deleted"]
    assert column["data_type"] == "boolean", f"{table}.is_deleted 类型应为 boolean，实为 {column}"
    assert column["udt_name"] == "bool"


@pytest.mark.parametrize("table", FROZEN_TABLES)
@pytest.mark.parametrize("column_name", ["created_at", "updated_at"])
def test_timestamps_are_timestamptz(db_conn, table: str, column_name: str) -> None:
    """断言：``created_at`` / ``updated_at`` 为 timestamptz。

    Args:
        db_conn: 隔离测试库连接。
        table: 表名。
        column_name: 列名。
    """
    column = _columns(db_conn, table)[column_name]
    assert column["data_type"] == "timestamp with time zone", (
        f"{table}.{column_name} 应为 timestamptz，实为 {column['data_type']}"
    )


@pytest.mark.parametrize("table", FROZEN_TABLES)
def test_id_is_bigint_identity(db_conn, table: str) -> None:
    """断言：``id`` 为 bigint GENERATED ALWAYS AS IDENTITY。

    Args:
        db_conn: 隔离测试库连接。
        table: 表名。
    """
    column = _columns(db_conn, table)["id"]
    assert column["data_type"] == "bigint", f"{table}.id 应为 bigint，实为 {column['data_type']}"
    assert column["is_identity"] == "YES", f"{table}.id 应为 IDENTITY 列"


def test_pois_geom_is_generated_geography(db_conn) -> None:
    """断言：``pois.geom`` 为 geography(Point,4326) GENERATED STORED。

    Args:
        db_conn: 隔离测试库连接。
    """
    column = _columns(db_conn, "pois")["geom"]
    assert column["udt_name"] == "geography", f"pois.geom 应为 geography，实为 {column}"

    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT a.attgenerated, pg_get_expr(d.adbin, d.adrelid)
            FROM pg_attribute a
            LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
            WHERE a.attrelid = 'pois'::regclass AND a.attname = 'geom'
            """
        )
        row = cur.fetchone()
    assert row is not None, "pg_attribute 中未找到 pois.geom"
    attgenerated, expression = row
    assert attgenerated == "s", f"pois.geom 应为 STORED 生成列，实为 {attgenerated}"
    assert "st_makepoint" in (expression or "").lower(), f"pois.geom 生成表达式异常：{expression}"


def test_frozen_columns_match_schema_json(db_conn, schema_dir) -> None:
    """断言：Flyway 建出的列与 A4 的 schema JSON（字段契约）逐列一致。

    这是「A2 的 Flyway 与 A4 的 DDL 不一致即为缺陷」的直接检验。

    Args:
        db_conn: 隔离测试库连接。
        schema_dir: A4 schema JSON 目录。
    """
    for table in FROZEN_TABLES:
        schema = json.loads((schema_dir / f"{table}.schema.json").read_text(encoding="utf-8"))
        db_columns = _columns(db_conn, table)
        contract_columns = {col["name"]: col for col in schema["x-columns"]}

        missing = set(contract_columns) - set(db_columns)
        assert not missing, f"{table} 缺少契约字段：{sorted(missing)}"

        for name, contract in contract_columns.items():
            actual = db_columns[name]
            expected_type = contract["postgres_type"].lower()
            actual_type = actual["data_type"].lower()
            # schema JSON 使用的 PostgreSQL 别名 → information_schema 的标准名
            type_alias = {
                "timestamptz": "timestamp with time zone",
                "timestamp": "timestamp without time zone",
            }
            expected_type = type_alias.get(expected_type, expected_type)

            if expected_type.startswith("varchar"):
                assert actual_type == "character varying", (
                    f"{table}.{name} 类型不符：期望 {expected_type}，实为 {actual_type}"
                )
                # 长度从 postgres_type（如 varchar(128)）解析
                expected_length = int(expected_type.split("(")[1].rstrip(")"))
                assert actual["max_length"] == expected_length, (
                    f"{table}.{name} 长度不符：期望 {expected_length}，实为 {actual['max_length']}"
                )
            elif expected_type.startswith("numeric"):
                assert actual_type == "numeric", (
                    f"{table}.{name} 类型不符：期望 {expected_type}，实为 {actual_type}"
                )
                precision, _, scale = expected_type.partition("(")
                expected_precision, expected_scale = (
                    scale.rstrip(")").split(",") if scale else ("", "")
                )
                assert str(actual["numeric_precision"]) == expected_precision, (
                    f"{table}.{name} 精度不符：期望 {expected_precision}，"
                    f"实为 {actual['numeric_precision']}"
                )
                assert str(actual["numeric_scale"]) == expected_scale.strip(), (
                    f"{table}.{name} 小数位不符：期望 {expected_scale.strip()}，"
                    f"实为 {actual['numeric_scale']}"
                )
            elif expected_type.startswith("geography"):
                # geography 在 information_schema 中登记为 user-defined，需比对完整类型
                assert actual["udt_name"] == "geography", (
                    f"{table}.{name} 应为 geography，实为 {actual['udt_name']}"
                )
                assert actual["full_type"].lower() == expected_type.replace(" ", "").lower(), (
                    f"{table}.{name} 完整类型不符：期望 {expected_type}，实为 {actual['full_type']}"
                )
            else:
                assert actual_type == expected_type, (
                    f"{table}.{name} 类型不符：期望 {expected_type}，实为 {actual_type}"
                )


# ---------------------------------------------------------------------------
# 4. 触发器
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("table", FROZEN_TABLES)
def test_updated_at_trigger_refreshes_on_update(db_conn, table: str) -> None:
    """断言：``updated_at`` 在 UPDATE 时自动刷新。

    Args:
        db_conn: 隔离测试库连接。
        table: 表名。
    """
    if table == "locations":
        location_id = insert_locations(db_conn, [location_row()])[0]
        key_sql = "UPDATE locations SET name = name || '-t' WHERE id = %s"
        args = (location_id,)
    elif table == "location_scores":
        location_id = insert_locations(db_conn, [location_row()])[0]
        with db_conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO location_scores (location_id, total_score, dimensions, model_version,
                                            risk_level, evaluated_at)
                VALUES (%s, 80.0, '[]'::jsonb, 'xgb-loc-v1', 'LOW', now())
                RETURNING id
                """,
                (location_id,),
            )
            score_id = cur.fetchone()[0]
        db_conn.commit()
        key_sql = "UPDATE location_scores SET total_score = 81.0 WHERE id = %s"
        args = (score_id,)
    else:
        poi_id = insert_pois(db_conn, [poi_row()])[0]
        key_sql = "UPDATE pois SET name = name || '-t' WHERE id = %s"
        args = (poi_id,)

    with db_conn.cursor() as cur:
        cur.execute(f"SELECT updated_at FROM {table} WHERE id = %s", args)
        before = cur.fetchone()[0]
        cur.execute("SELECT pg_sleep(0.05)")
        cur.execute(key_sql, args)
        cur.execute(f"SELECT updated_at FROM {table} WHERE id = %s", args)
        after = cur.fetchone()[0]
    db_conn.commit()

    assert after > before, f"{table}.updated_at 未被触发器刷新（before={before}, after={after}）"


def test_updated_at_trigger_exists_on_all_frozen_tables(db_conn) -> None:
    """断言：三张冻结表均注册了 updated_at 触发器。

    Args:
        db_conn: 隔离测试库连接。
    """
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.relname, t.tgname
            FROM pg_trigger t
            JOIN pg_class c ON c.oid = t.tgrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE NOT t.tgisinternal AND n.nspname = 'public'
              AND t.tgname LIKE 'trg_%_updated_at'
            """
        )
        triggers = {row[0]: row[1] for row in cur.fetchall()}
    for table in FROZEN_TABLES:
        assert table in triggers, f"{table} 缺少 updated_at 触发器"


# ---------------------------------------------------------------------------
# 5. 空间索引
# ---------------------------------------------------------------------------
def test_gist_index_exists_on_pois_geom(db_conn) -> None:
    """断言：``pois.geom`` 上存在 GiST 索引。

    Args:
        db_conn: 隔离测试库连接。
    """
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT indexname, indexdef FROM pg_indexes
            WHERE schemaname = 'public' AND tablename = 'pois' AND indexdef ILIKE '%gist%'
            """
        )
        rows = cur.fetchall()
    assert rows, "pois.geom 上缺少 GiST 空间索引"
    assert any("geom" in definition for _, definition in rows)


@pytest.mark.parametrize("radius_m", [500, 1000, 3000])
def test_radius_query_uses_spatial_index(db_conn, radius_m: int) -> None:
    """断言：500m / 1km / 3km 半径查询走空间索引（不产生全表顺序扫描）。

    Args:
        db_conn: 隔离测试库连接。
        radius_m: 半径（米）。
    """
    with db_conn.cursor() as cur:
        cur.execute("SET enable_seqscan = off")
        cur.execute(
            """
            EXPLAIN (FORMAT JSON)
            SELECT id FROM pois
            WHERE ST_DWithin(
                geom,
                ST_SetSRID(ST_MakePoint(121.4737, 31.2304), 4326)::geography,
                %s
            )
            """,
            (radius_m,),
        )
        plan = cur.fetchone()[0][0]["Plan"]
    node_types = {plan["Node Type"]}
    stack = [plan]
    while stack:
        node = stack.pop()
        stack.extend(node.get("Plans", []))
        node_types.add(node["Node Type"])

    assert "Index Scan" in node_types or "Bitmap Index Scan" in node_types, (
        f"{radius_m}m 半径查询未走索引，计划节点：{node_types}"
    )


def test_radius_helper_functions_exist(db_conn) -> None:
    """断言：500m / 1km / 3km 半径圈函数存在（看板接口 3 的数据层能力）。

    Args:
        db_conn: 隔离测试库连接。
    """
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT proname FROM pg_proc p
            JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = 'public' AND proname LIKE 'pois_within%'
            ORDER BY proname
            """
        )
        functions = [row[0] for row in cur.fetchall()]
    assert "pois_within_radius" in functions, f"缺少通用半径函数：{functions}"
    for name in ("pois_within_500m", "pois_within_1km", "pois_within_3km"):
        assert name in functions, f"缺少半径函数 {name}：{functions}"


# ---------------------------------------------------------------------------
# 6. 数据来源标记
# ---------------------------------------------------------------------------
def test_pois_source_domain_matches_contract(db_conn) -> None:
    """断言：``pois.source`` 取值域为 AMAP / BAIDU / NBS / FIXTURE。

    Args:
        db_conn: 隔离测试库连接。
    """
    from factories.evaluate_factory import DATA_SOURCES

    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT pg_get_constraintdef(oid) FROM pg_constraint
            WHERE conrelid = 'pois'::regclass AND conname = 'ck_pois_source'
            """
        )
        row = cur.fetchone()
    assert row is not None, "pois 缺少 ck_pois_source CHECK 约束"
    for source in DATA_SOURCES:
        assert source in row[0], f"pois.source 取值域缺少 {source}：{row[0]}"


def test_pois_source_column_is_not_null_and_populated(db_conn) -> None:
    """断言：``pois.source`` 为非空列，且落库时必被填充。

    ``source`` 是数据真实性的**源头字段** —— 它决定响应中的 ``data_source``
    被映射为 FIXTURE 还是 LIVE。若该列可空或缺省，合成数据可能被标成 LIVE。

    Args:
        db_conn: 隔离测试库连接。
    """
    column = _columns(db_conn, "pois")["source"]
    assert column["nullable"] == "NO", "pois.source 必须为 NOT NULL"
    assert column["default"] is None, "pois.source 不应有默认值（来源必须显式标注）"

    from factories.db_factory import insert_pois, poi_row

    for source in ("FIXTURE", "AMAP", "BAIDU", "NBS"):
        insert_pois(db_conn, [poi_row(source=source)])

    with db_conn.cursor() as cur:
        cur.execute("SELECT DISTINCT source FROM pois ORDER BY source")
        stored = {row[0] for row in cur.fetchall()}
    assert stored <= {"AMAP", "BAIDU", "NBS", "FIXTURE"}, stored
    assert "FIXTURE" in stored, "插入的 FIXTURE 来源未按原值落库"


def test_location_scores_evaluated_at_is_timestamptz_not_null(db_conn) -> None:
    """断言：``location_scores.evaluated_at`` 为 timestamptz 且非空。

    该字段记录**AI 评分时间**，用于评分回溯与「最近一次评分」查询。

    Args:
        db_conn: 隔离测试库连接。
    """
    column = _columns(db_conn, "location_scores")["evaluated_at"]
    assert column["data_type"] == "timestamp with time zone", column
    assert column["nullable"] == "NO", "location_scores.evaluated_at 必须为 NOT NULL"

    from datetime import datetime, timezone

    from factories.db_factory import insert_location_scores, insert_locations, location_row

    location_id = insert_locations(db_conn, [location_row()])[0]
    score_id = insert_location_scores(
        db_conn,
        [
            {
                "location_id": location_id,
                "total_score": 80.0,
                "dimensions": "[]",
                "model_version": "xgb-loc-v1",
                "risk_level": "LOW",
                "evaluated_at": datetime.now(timezone.utc),
                "is_deleted": False,
            }
        ],
    )[0]
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT evaluated_at FROM location_scores WHERE id = %s", (score_id,)
        )
        assert cur.fetchone()[0] is not None, "evaluated_at 未被写入"


def test_data_source_mapping_function_marks_fixture_and_live(db_conn) -> None:
    """断言：``aisspro_data_source()`` 将 FIXTURE 映射为 FIXTURE、其余映射为 LIVE。

    Args:
        db_conn: 隔离测试库连接。
    """
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT aisspro_data_source('FIXTURE'), aisspro_data_source('AMAP'),
                   aisspro_data_source('BAIDU'), aisspro_data_source('NBS')
            """
        )
        row = cur.fetchone()
    assert row[0] == "FIXTURE", "FIXTURE 必须映射为 FIXTURE（合成数据如实标注）"
    assert row[1] == row[2] == row[3] == "LIVE", "真实来源必须映射为 LIVE"


def test_synthetic_data_is_marked_in_fixture_manifest(repo_root) -> None:
    """断言：合成数据产物带有 ``SYNTHETIC DATA`` 标记（禁止以真实数据冒充）。

    Args:
        repo_root: 仓库根目录。
    """
    manifest_path = repo_root / "06_数据工程" / "data" / "fixtures" / "manifest.json"
    if not manifest_path.exists():
        pytest.skip("待环境就绪后执行：A4 fixture manifest 未生成")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    serialized = json.dumps(manifest, ensure_ascii=False)
    assert "SYNTHETIC" in serialized, "fixture manifest 缺少 SYNTHETIC DATA 标记"


# ---------------------------------------------------------------------------
# 7. 枚举一致性（与 A4 src/contracts.py 同源）
# ---------------------------------------------------------------------------
def test_brand_type_accepts_all_six_values(db_conn) -> None:
    """断言：``locations.brand_type`` 接受全部 6 个业态值。

    Args:
        db_conn: 隔离测试库连接。
    """
    from factories.evaluate_factory import BRAND_TYPES

    for brand_type in BRAND_TYPES:
        location_id = insert_locations(db_conn, [location_row(brand_type=brand_type)])[0]
        with db_conn.cursor() as cur:
            cur.execute("SELECT brand_type FROM locations WHERE id = %s", (location_id,))
            assert cur.fetchone()[0] == brand_type


def test_pois_category_accepts_all_eight_values(db_conn) -> None:
    """断言：``pois.category`` 接受全部 8 个业态值。

    Args:
        db_conn: 隔离测试库连接。
    """
    from factories.evaluate_factory import POI_CATEGORIES

    for category in POI_CATEGORIES:
        insert_pois(db_conn, [poi_row(category=category)])


def test_brand_type_and_poi_category_domains_are_independent(db_conn) -> None:
    """断言：``brand_type`` 与 ``category`` 两个枚举相互独立，不共用取值域。

    看板裁决：brand_type 6 值（餐饮/零售/咖啡/便利店/服饰/健身），
    pois.category 8 值（餐饮/零售/医疗/教育/交通/办公/休闲娱乐/居住）。
    「咖啡 / 便利店 / 服饰 / 健身」是 brand_type 独有，「医疗 / 教育 / 交通 / 办公 / 居住」是 category 独有。

    Args:
        db_conn: 隔离测试库连接。
    """
    from factories.evaluate_factory import BRAND_TYPES, POI_CATEGORIES

    brand_only = set(BRAND_TYPES) - set(POI_CATEGORIES)
    category_only = set(POI_CATEGORIES) - set(BRAND_TYPES)
    assert brand_only, "两个枚举不应完全重合"
    assert category_only, "两个枚举不应完全重合"

    # brand_type 独有值不得出现在 category 的 CHECK 约束中
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT pg_get_constraintdef(oid) FROM pg_constraint
            WHERE conrelid = 'pois'::regclass AND conname = 'ck_pois_category'
            """
        )
        category_constraint = cur.fetchone()[0]
        cur.execute(
            """
            SELECT pg_get_constraintdef(oid) FROM pg_constraint
            WHERE conrelid = 'locations'::regclass AND conname = 'ck_locations_brand_type'
            """
        )
        brand_constraint = cur.fetchone()[0]

    for value in brand_only:
        assert value not in category_constraint, f"category 约束错误地包含 brand_type 专有值 {value}"
    for value in category_only:
        assert value not in brand_constraint, f"brand_type 约束错误地包含 category 专有值 {value}"


def test_risk_level_domain_matches_contract(db_conn) -> None:
    """断言：``location_scores.risk_level`` 取值域为 LOW / MEDIUM / HIGH。

    Args:
        db_conn: 隔离测试库连接。
    """
    from factories.evaluate_factory import RISK_LEVELS

    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT pg_get_constraintdef(oid) FROM pg_constraint
            WHERE conrelid = 'location_scores'::regclass AND conname = 'ck_location_scores_risk_level'
            """
        )
        row = cur.fetchone()
    assert row is not None, "location_scores 缺少 risk_level CHECK 约束"
    for level in RISK_LEVELS:
        assert level in row[0], f"risk_level 取值域缺少 {level}：{row[0]}"


def test_enums_match_data_engineer_contracts_module(db_conn) -> None:
    """断言：数据库 CHECK 约束与 A4 ``src/contracts.py`` 的枚举完全一致。

    Args:
        db_conn: 隔离测试库连接。
    """
    from src.contracts import BRAND_TYPES, DATA_SOURCES, POI_CATEGORIES, RISK_LEVELS

    checks = {
        "ck_locations_brand_type": ("locations", BRAND_TYPES),
        "ck_pois_category": ("pois", POI_CATEGORIES),
        "ck_pois_source": ("pois", DATA_SOURCES),
        "ck_location_scores_risk_level": ("location_scores", RISK_LEVELS),
    }
    with db_conn.cursor() as cur:
        for constraint, (table, expected) in checks.items():
            cur.execute(
                """
                SELECT pg_get_constraintdef(oid) FROM pg_constraint
                WHERE conrelid = %s::regclass AND conname = %s
                """,
                (table, constraint),
            )
            row = cur.fetchone()
            assert row is not None, f"{table} 缺少约束 {constraint}"
            for value in expected:
                assert f"'{value}'" in row[0], f"{constraint} 缺少取值 {value}：{row[0]}"
