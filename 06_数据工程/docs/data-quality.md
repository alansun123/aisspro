# AISSPRO 数据质量规则与报告规范（US-016）

> **文档编号**：DQ-202612-001
> **版本**：v1.0（Sprint 1 · 垂直切片 MVP）
> **维护人**：A4 DataEngineer
> **关联用户故事**：US-014（同步状态与日志）、US-015（手动触发单次更新）、US-016（数据质量报告）

---

## 〇、执行方式

```bash
# 1) 生成/刷新合成数据（质量校验的数据来源）
python scripts/seed_fixtures.py

# 2) 执行全量质量校验，生成报告
python scripts/run_quality_checks.py

# 3) Airflow 管道内自动执行（quality_check 任务）
#    报告输出：06_数据工程/data/quality/quality_report.md + quality_report.json
```

* 规则实现：`06_数据工程/src/quality/rules.py`（纯 pandas，不依赖数据库）
* 数据集与规则绑定：`06_数据工程/src/quality/datasets.py`
* 报告模板：`06_数据工程/docs/templates/quality-report-template.md`
* 退出码：`0` = 全部 HIGH 级规则通过；`1` = 存在 HIGH 级问题（**阻断发布**）

---

## 一、质量维度与规则清单

| 规则号 | 维度 | 规则名 | 适用数据集 | 阈值 | 级别 |
|---|---|---|---|---|---|
| DQ-C-001 | 完整性 | POI 必填字段完整性 | pois | 非空率 ≥ 99% | HIGH |
| DQ-C-002 | 完整性 | POI 地址空值率 | pois | ≤ 5% | MEDIUM |
| DQ-C-010 | 完整性 | 人口数据必填字段完整性 | population_density | 非空率 ≥ 99% | HIGH |
| DQ-C-020 | 完整性 | 租金样本必填字段完整性 | rent_samples | 非空率 ≥ 99% | HIGH |
| DQ-C-030 | 完整性 | 交通站点必填字段完整性 | transport_stations | 非空率 ≥ 99% | HIGH |
| DQ-C-040 | 完整性 | 竞品必填字段完整性 | competitors | 非空率 ≥ 99% | HIGH |
| DQ-U-001 | 唯一性 | POI 源系统键唯一性 | pois | 0 重复 | HIGH |
| DQ-U-010 | 唯一性 | 行政区划代码唯一性 | population_density | 0 重复 | HIGH |
| DQ-U-020 | 唯一性 | 租金样本键唯一性 | rent_samples | 0 重复 | HIGH |
| DQ-U-030 | 唯一性 | 交通站点键唯一性 | transport_stations | 0 重复 | HIGH |
| DQ-U-040 | 唯一性 | 竞品键唯一性 | competitors | 0 重复 | HIGH |
| DQ-V-001 | 有效性 | POI 业态取值域 | pois | 枚举内 | HIGH |
| DQ-V-002 | 有效性 | POI 经度范围 | pois | [-180, 180] | HIGH |
| DQ-V-003 | 有效性 | POI 纬度范围 | pois | [-90, 90] | HIGH |
| DQ-V-004 | 有效性 | POI 评分范围 | pois | [0, 5] | HIGH |
| DQ-V-005 | 有效性 | POI 真实性标识 | pois | LIVE / FIXTURE | HIGH |
| DQ-V-010 | 有效性 | 人口密度为正 | population_density | > 0 | HIGH |
| DQ-V-011 | 有效性 | 0-14 岁人口占比范围 | population_density | [0, 100] | HIGH |
| DQ-V-020 | 有效性 | 租金单价为正 | rent_samples | > 0 | HIGH |
| DQ-V-021 | 有效性 | 租金单价合理区间 | rent_samples | [100, 5000] | HIGH |
| DQ-V-030 | 有效性 | 交通设施类型取值域 | transport_stations | 枚举内 | HIGH |
| DQ-V-031 | 有效性 | 日均客流为正 | transport_stations | > 0 | HIGH |
| DQ-V-040 | 有效性 | 竞品业态取值域 | competitors | 枚举内 | HIGH |
| DQ-V-041 | 有效性 | 竞品评分范围 | competitors | [0, 5] | HIGH |
| DQ-T-001 | 时效性 | POI 数据时效性 | pois | ≤ 30 天 | HIGH |
| DQ-T-010 | 时效性 | 人口数据时效性 | population_density | ≤ 30 天 | HIGH |
| DQ-T-020 | 时效性 | 租金数据时效性 | rent_samples | ≤ 30 天 | HIGH |
| DQ-T-030 | 时效性 | 交通数据时效性 | transport_stations | ≤ 30 天 | HIGH |
| DQ-T-040 | 时效性 | 竞品数据时效性 | competitors | ≤ 30 天 | HIGH |
| DQ-D-001 | 分布合理性 | POI 业态分布 | pois | 最小类别占比 ≥ 0.5% | LOW |
| DQ-S-001 | 一致性 | 跨源坐标一致性 | 通用 | 分组内偏差 ≤ 0.0005 度 | MEDIUM |
| DQ-S-002 | 一致性 | 参照完整性（子表外键存在） | 通用 | 0 孤儿 | HIGH |

阈值可在 `QualityChecker(thresholds=...)` 中覆盖，默认值见 `src/quality/rules.py::DEFAULT_THRESHOLDS`。

---

## 二、判定与处置

| 级别 | 含义 | 处置 |
|---|---|---|
| **HIGH** | 影响业务可用性 / 数据可信度 | **阻断**：Airflow `quality_check` 任务抛错，管道失败；发布流程禁止放行 |
| **MEDIUM** | 影响数据完整性但可用 | 告警：记录到质量报告，由数据负责人跟踪修复 |
| **LOW** | 分布类提示 | 提示：写入报告，供特征工程与模型调优参考 |

* 质量得分 = 通过规则数 / 总规则数 × 100%
* 单个数据集只要存在未通过的 HIGH 级规则，该数据集判定为 **不通过**

---

## 三、报告内容规范

每份质量报告必须包含：

1. **数据集元信息**：数据集名、`data_source`（LIVE/FIXTURE）、生成时间、记录数、质量得分、总体结论；
2. **规则明细表**：规则号、规则名、维度、级别、阈值、实测值、结论、说明；
3. **备注**：合成数据声明、异常说明、待办；
4. **机器可读副本**：`quality_report.json`（供 Backend / 监控采集）。

模板见 `docs/templates/quality-report-template.md`；实际样例见
`06_数据工程/data/quality/quality_report.md`（运行 `scripts/run_quality_checks.py` 后生成）。

---

## 四、与看板用户故事的对应

| 用户故事 | 本迭代实现 | 状态 |
|---|---|---|
| US-013 定时数据更新任务（每日/每周） | `pipelines/poi_data_pipeline.py`（每日 02:00，`catchup=False`，增量 upsert） | ✅ |
| US-014 查看数据同步状态和日志 | `pipelines/tasks.py::check_sources` + `publish_report`（`data/staging/pipeline_summary.md`） | ✅ |
| US-015 手动触发单次更新 | `python scripts/seed_fixtures.py` / `scripts/load_to_postgis.py` / Airflow 手动触发 | ✅ |
| US-016 查看数据质量报告 | 本文档 + `scripts/run_quality_checks.py` + 报告模板 | ✅ |

---

## 五、当前基线（Sprint 1）

| 数据集 | 记录数 | 规则数 | 得分 | 结论 |
|---|---|---|---|---|
| pois | 1500 | 10 | 100% | ✅ 通过 |
| population_density | 8 | 5 | 100% | ✅ 通过 |
| rent_samples | 420 | 5 | 100% | ✅ 通过 |
| transport_stations | 160 | 5 | 100% | ✅ 通过 |
| competitors | 320 | 5 | 100% | ✅ 通过 |

> 数据来源：SYNTHETIC DATA（合成数据），`data_source=FIXTURE`。
