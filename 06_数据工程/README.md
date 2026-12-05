# AISSPRO 数据工程层（A4 DataEngineer）

> **AI智能选址系统** · Sprint 1 垂直切片 MVP · 多源采集与 ETL 管道
>
> ⚠ **本迭代产出全部为 SYNTHETIC DATA（合成数据）**：外部 API Key 未提供（看板 D2），
> 数据层以「密钥可插拔 + fixture 回退」方式运行，所有产出标注 `data_source=FIXTURE`。

---

## 目录结构

```
06_数据工程/
├── README.md                     本文件
├── requirements.txt              Python 依赖
├── pyproject.toml                Black / isort 配置（行宽 100）
├── setup.cfg                     flake8 配置（行宽 100）
├── src/
│   ├── config.py                 配置（密钥只走环境变量）
│   ├── contracts.py              枚举与归一化规则
│   ├── coords.py                 坐标纠偏 WGS84 / GCJ-02 / BD-09
│   ├── schema_spec.py            数据契约单一事实来源（表/字段元数据）
│   ├── sources/                  可插拔数据源适配层
│   │   ├── base.py               SourceAdapter 抽象接口 + 注册表
│   │   ├── amap_poi.py           高德 POI
│   │   ├── baidu_poi.py          百度 POI
│   │   ├── nbs_population.py     国家统计局人口
│   │   ├── transport.py          地铁/公交/停车场
│   │   ├── competitor.py         竞品门店
│   │   └── records.py            标准化字段规范
│   ├── fixtures/generator.py     合成数据生成器（固定种子）
│   ├── quality/                  数据质量规则（US-016）
│   └── storage/postgis.py        PostGIS 入库（幂等 upsert）
├── pipelines/
│   ├── poi_data_pipeline.py      Airflow DAG（每日 02:00 / 增量 / catchup=False）
│   ├── tasks.py                  DAG 任务实现（可脱离 Airflow 单测）
│   └── _airflow_compat.py        无 Airflow 环境的兼容层
├── db/ddl/                       PostGIS DDL（A2 转 Flyway）
│   ├── 001_extensions.sql
│   ├── 002_core_tables.sql       pois + poi_attributes
│   ├── 003_support_tables.sql    人口 / 租金 / 交通 / 竞品
│   ├── 004_indexes.sql           GiST + 业务索引
│   └── 005_radius_functions.sql  500m / 1km / 3km 半径圈查询函数
├── schemas/*.json                JSON Schema 数据契约（由 schema_spec 生成）
├── docs/
│   ├── data-dictionary.md        ⭐ 数据字典（Backend 建表 / AIEngineer 取数的唯一依据）
│   ├── data-quality.md           质量规则与报告规范（US-016）
│   └── templates/                质量报告模板
├── scripts/
│   ├── seed_fixtures.py          生成合成数据（--verify 可复现自检）
│   ├── load_to_postgis.py        导入 PostGIS
│   ├── run_quality_checks.py     质量校验并出报告
│   └── generate_schemas.py       由 schema_spec 生成 schemas/*.json
├── data/fixtures/                合成数据（纳入版本管理，供多 Agent 联调）
└── tests/                        pytest 用例
```

---

## 快速开始

```bash
cd 06_数据工程

# 1) 安装依赖（Python 3.10+，本机 3.12 可用）
pip install -r requirements.txt

# 2) 生成合成数据（固定种子 20261205，两次运行逐字节一致）
python scripts/seed_fixtures.py --verify

# 3) 执行质量校验（US-016）
python scripts/run_quality_checks.py

# 4) 导入 PostGIS（需本地有 PostgreSQL 15 + PostGIS）
export DATABASE_URL="postgresql://aisspro:dev_only_change_me@localhost:5432/aisspro"
python scripts/load_to_postgis.py --apply-ddl --check-radius 121.4737 31.2304 --radius 500

# 5) 跑测试（无外部服务时集成用例 skip）
pytest tests -q

# 6) 跑集成测试（起一次性 PostGIS + Redis 容器，与 CI 命令一致）
./scripts/run_integration_tests.sh
```

---

## 集成测试（`-m integration`）

集成用例统一带 `integration` marker（已在 `pyproject.toml` 注册），覆盖
`tests/test_postgis.py`（真实 PostGIS）与 `tests/test_redis_integration.py`（真实 Redis + PostGIS 端到端）。

连接信息解析顺序（`tests/conftest.py`）：

| 服务 | 优先 | 兜底（与 CI job env 同名） |
|---|---|---|
| PostGIS | `POSTGIS_TEST_DSN` | `POSTGRES_HOST` / `POSTGRES_PORT` / `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` |
| Redis | `REDIS_TEST_URL` / `REDIS_URL` | `REDIS_HOST` / `REDIS_PORT` / `REDIS_DB` / `REDIS_PASSWORD` |

**严格模式（禁止空跑）**：

* 显式 `-m integration` 运行时，未配置 PostGIS / Redis 属于配置错误 → 用例**失败**（不 skip）；
* 显式 `-m integration` 但选中数为 0 → `UsageError` 直接失败（退出码 4）；
* 默认全量运行（无 `-m`）缺服务则 skip，开发机无数据库也能跑单测。

```bash
# CI 等价命令
python -m pytest tests -v --tb=short -m integration
```

Redis 侧实现为 `src/storage/cache.py` 的 `RadiusQueryCache`（半径查询结果缓存）：
未配置 Redis / 未装客户端 / 后端故障时自动降级为直通，不影响查询主链路。

---

## 数据源可插拔（切真实源只改 .env，不改代码）

在仓库根目录 `.env` 中填入密钥即可，**无需修改任何代码**：

```dotenv
AMAP_API_KEY=...
BAIDU_API_KEY=...
NBS_API_KEY=...
```

| 情况 | 行为 |
|---|---|
| 密钥已配置 | 适配器 `available()=True`，`data_source=LIVE`，走真实 API |
| 密钥缺失/留空 | 适配器 `available()=False`，自动回退 fixture，`data_source=FIXTURE` |

密钥 **只从环境变量读取**，代码与仓库内不出现任何明文密钥。

---

## 坐标口径

| 坐标系 | 来源 | 处理 |
|---|---|---|
| WGS84 | 统计局 / 用户输入 | 直接落库 |
| GCJ-02 | 高德 | `gcj02_to_wgs84()` 纠偏 |
| BD-09 | 百度 | `bd09_to_wgs84()` 纠偏 |

全库统一 WGS84；`geom` 为 PostGIS 生成列，半径查询用 `geography` + `ST_DWithin`（单位：米）。

**中国境外坐标不做偏移，原样返回**：四个方向的转换函数
（`wgs84_to_gcj02` / `gcj02_to_wgs84` / `gcj02_to_bd09` / `bd09_to_gcj02`）统一复用
`out_of_china()` 判定，因此 `wgs84_to_bd09` 与 `bd09_to_wgs84` 在境内外行为一致且互为镜像。
（缺陷 D-002 修复，回归用例见 `tests/test_coords.py`）

---

## Airflow

DAG `poi_data_pipeline`：每日 **02:00**（`0 2 * * *`）、`catchup=False`、增量 upsert、失败重试 2 次。

```bash
# 调度器加载前确保 PYTHONPATH 包含本目录
export PYTHONPATH=$PWD/06_数据工程:$PYTHONPATH
airflow dags list | grep poi_data_pipeline
```

本迭代环境未安装 Airflow，兼容层让 DAG **可导入、可单元测试**（`tests/test_dag.py`）。

---

## 数据契约

* **权威文档**：`docs/data-dictionary.md`
* **机器可读**：`schemas/*.json`（JSON Schema draft 2020-12）
* **单一事实来源**：`src/schema_spec.py` → `python scripts/generate_schemas.py`
* **一致性门禁**：`pytest tests/test_contract.py` 自动比对「看板冻结字段 ↔ 字典 ↔ Schema ↔ DDL」

---

## 合成数据复现性

```bash
python scripts/seed_fixtures.py --verify
# [OK] 复现性自检通过：... 与重新生成结果逐字节一致 (seed=20261205)
```

`data/fixtures/manifest.json` 记录各文件 sha256，可用于 CI 回归比对。

---

## 相关 Agent 协作点

| 对象 | 需要什么 | 在哪里 |
|---|---|---|
| **A2 Backend** | 按 `docs/data-dictionary.md` + `db/ddl/*.sql` 写 Flyway 迁移（`locations` / `location_scores` / `pois`） | 看板 V3 |
| **A3 AIEngineer** | 按本文档取数做 5 维特征；`pois` + 4 张扩展表即为全部特征来源 | 看板 V2 |
| **A1 Frontend** | 响应字段 `data_source` 必须是 `FIXTURE` / `LIVE`，不得混用 | 看板契约冻结 |
| **A5 QA** | 用 `docs/data-quality.md` 的规则集做数据质量验收 | US-016 |
| **A6 DevOps** | PostGIS 初始化需 `CREATE EXTENSION postgis`；Airflow 需挂载本目录并设置 PYTHONPATH | 看板 V0/V6 |
