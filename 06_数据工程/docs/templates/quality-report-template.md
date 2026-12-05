# 数据质量报告 · {{DATASET_NAME}}

> 模板文件：报告生成时替换 `{{...}}` 占位符。
> 实际生成：`python scripts/run_quality_checks.py` → `06_数据工程/data/quality/quality_report.md`

| 项 | 值 |
|---|---|
| 数据集 | {{DATASET_NAME}} |
| 数据来源 | `{{DATA_SOURCE}}`（LIVE=真实 API / FIXTURE=合成数据） |
| 生成时间 | {{GENERATED_AT}} |
| 记录数 | {{ROW_COUNT}} |
| 质量得分 | {{SCORE}}% |
| 总体结论 | {{CONCLUSION}} |

## 规则明细

| 规则号 | 规则名 | 维度 | 级别 | 阈值 | 实测 | 结论 | 说明 |
|---|---|---|---|---|---|---|---|
| {{RULE_ID}} | {{RULE_NAME}} | {{DIMENSION}} | {{SEVERITY}} | {{THRESHOLD}} | {{METRIC}} | {{PASS_FAIL}} | {{MESSAGE}} |

## 未通过规则处置计划

| 规则号 | 严重级别 | 根因 | 处置动作 | 责任人 | 计划完成时间 |
|---|---|---|---|---|---|
| {{RULE_ID}} | {{SEVERITY}} | {{ROOT_CAUSE}} | {{ACTION}} | {{OWNER}} | {{DUE}} |

## 备注

- {{NOTE}}
- 当前数据来源为 **SYNTHETIC DATA（合成数据）** 时，必须保留合成数据声明，不得表述为真实数据。
