# SYNTHETIC DATA（合成数据）

> **本目录内全部数据均为程序生成的合成数据（SYNTHETIC DATA），不是真实世界数据，
> 不得用于任何业务决策、对外汇报或甲方验收对标。**

| 项 | 值 |
|---|---|
| 随机种子 | `20261205`（固定，两次运行产出完全一致） |
| 快照日期 | `2026-12-05` |
| 坐标系 | WGS84 |
| 数据来源标识 | `data_source=FIXTURE`、`source=FIXTURE` |

## 文件说明

| 文件 | 内容 | 主要消费方 |
|---|---|---|
| `pois.csv` | POI 基础数据（多业态、多坐标点） | Backend（`pois` 表）、AIEngineer |
| `population_density.csv` | 行政区划人口密度、年龄结构、收入 | AIEngineer（人口维度特征） |
| `rent_samples.csv` | 租金水平样本（元/m²/月） | AIEngineer（租金性价比维度） |
| `transport_stations.csv` | 地铁/公交/停车场站点与客流 | AIEngineer（人流量/可达性维度） |
| `competitors.csv` | 竞品门店与估算客流 | AIEngineer（竞争环境维度） |
| `manifest.json` | 种子、行数、各文件 sha256 | 回归校验、复现验证 |

## 读取方式

CSV 首行是 `#` 开头的合成数据声明，读取时需忽略该行：

```python
import pandas as pd

df = pd.read_csv("data/fixtures/pois.csv", comment="#")
```

重新生成（结果与仓库内文件逐字节一致）：

```bash
python scripts/seed_fixtures.py
```
