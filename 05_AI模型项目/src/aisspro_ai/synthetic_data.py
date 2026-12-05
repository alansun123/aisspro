"""
合成数据生成模块（**SYNTHETIC DATA**）。

.. warning::
   **SYNTHETIC DATA 声明**
   甲方真实业务数据（品牌历史门店 / 成交 / 租金）截至 Sprint 1 尚未提供。
   本模块生成的候选点位、POI 数量、人口密度、租金以及各维度"真值"评分
   **全部为程序合成的模拟数据**，仅用于打通链路与验证方法学，
   其上的模型指标**不可直接对标真实业务准确率**。
   甲方数据到位后（合同 7.2 条），只需替换本模块的数据来源即可重新训练。

可复现性
--------
* 全部随机数来自 ``numpy.random.default_rng(seed)``，同一 seed 产出完全一致的数据集。
* 生成逻辑基于 5 个可观测输入属性（经纬度 / POI 数量 / 租金 / 人口密度）与
  业态系数构造"隐含真值"，再叠加可观测噪声，使模型存在**可学习的信号**
  与**不可消除的残差**，指标因此具备统计意义而非平凡接近 1.0。
"""

from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .features import (
    BRAND_CATEGORIES,
    BRAND_PROFILES,
    POP_DENSITY_REFERENCE,
    POI_COUNT_REFERENCE,
    RENT_REFERENCE,
    UNKNOWN_BRAND_PROFILE,
    haversine_km,
)

#: 数据来源标记，写入生成数据集的 ``data_source`` 列
SYNTHETIC_SOURCE = "SYNTHETIC"

#: 上海主要商业子中心（经度, 纬度, 人口加成系数），用于生成有层次的空间结构
_COMMERCIAL_SUB_CENTERS = (
    (121.4737, 31.2304, 1.00),  # 人民广场
    (121.5010, 31.2380, 0.85),  # 陆家嘴
    (121.4370, 31.1940, 0.78),  # 徐家汇
    (121.5130, 31.3030, 0.72),  # 五角场
    (121.4080, 31.1580, 0.62),  # 七宝
)

#: 住宅型次中心（人口密集但商业 POI 稀疏），用于制造"高人口 / 低曝光"的对比样本
_RESIDENTIAL_SUB_CENTERS = (
    (121.4900, 31.2600, 0.90),
    (121.4550, 31.2750, 0.82),
    (121.5250, 31.2150, 0.75),
    (121.3850, 31.2250, 0.68),
)

#: 各维度的观测噪声标准差（真值 → 观测标签）
_DIMENSION_NOISE = {
    "y_traffic": 5.0,
    "y_population": 6.0,
    "y_rent": 5.0,
    "y_competition": 6.5,
    "y_visibility": 6.0,
}


def _saturate(values: np.ndarray, reference: float) -> np.ndarray:
    """把数值压缩到 [0, 1]。

    Args:
        values: 输入数组。
        reference: 饱和参考上限。

    Returns:
        [0, 1] 数组。
    """
    return np.clip(values, 0.0, reference) / reference


def _sample_coordinates(
    rng: np.random.Generator, n_samples: int
) -> tuple:
    """采样候选点位坐标，混合商业中心与住宅次中心两种空间结构。

    Args:
        rng: 随机数生成器。
        n_samples: 采样数量。

    Returns:
        (经度数组, 纬度数组, 子中心加成系数数组)。
    """
    lng = np.empty(n_samples, dtype=float)
    lat = np.empty(n_samples, dtype=float)
    bonus = np.empty(n_samples, dtype=float)

    centers = _COMMERCIAL_SUB_CENTERS + _RESIDENTIAL_SUB_CENTERS
    weights = np.array([0.20, 0.16, 0.15, 0.12, 0.10, 0.09, 0.08, 0.06, 0.04], dtype=float)
    weights = weights / weights.sum()

    center_idx = rng.choice(len(centers), size=n_samples, p=weights)
    spread = rng.normal(0.0, 1.0, size=n_samples)

    for i in range(n_samples):
        clng, clat, cbonus = centers[center_idx[i]]
        # 80% 样本靠近子中心，20% 为均匀散布的零散点位
        if spread[i] > 0.84:
            lng[i] = rng.uniform(121.20, 121.62)
            lat[i] = rng.uniform(31.10, 31.38)
            bonus[i] = rng.uniform(0.25, 0.55)
        else:
            lng[i] = clng + rng.normal(0.0, 0.020)
            lat[i] = clat + rng.normal(0.0, 0.016)
            bonus[i] = cbonus

    return lng, lat, bonus


def generate_synthetic_dataset(
    n_samples: int = 3000,
    seed: int = 42,
    brand_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """生成可复现的合成候选点位数据集（含 5 维真值与适配标签）。

    标签说明：
        * ``y_traffic / y_population / y_rent / y_competition / y_visibility``：
          各维度观测得分（0–100，连续标签），由隐含真值叠加高斯噪声得到。
        * ``y_suitable``：选址适配二元标签（1=建议进入该点位，0=不建议），
          由 5 维真值按默认权重加权后与阈值比较得到。

    Args:
        n_samples: 生成样本数量。
        seed: 随机种子，相同 seed 结果完全一致。
        brand_types: 允许的业态列表，默认为模块内置的 6 类业态。

    Returns:
        数据集 DataFrame，含原始属性、5 维标签、适配标签与 ``data_source`` 列。

    Raises:
        ValueError: 当 n_samples 非正数时抛出。
    """
    if n_samples <= 0:
        raise ValueError("n_samples 必须为正整数")

    cats = list(brand_types) if brand_types else list(BRAND_CATEGORIES)
    rng = np.random.default_rng(seed)

    lng, lat, bonus = _sample_coordinates(rng, n_samples)
    dist_center = haversine_km(lng, lat)
    centrality = np.exp(-dist_center / 6.0)

    brand_idx = rng.integers(0, len(cats), size=n_samples)
    brand_list = [cats[i] for i in brand_idx]
    aff = np.array([BRAND_PROFILES[b]["population_affinity"] for b in brand_list])
    poi_sens = np.array([BRAND_PROFILES[b]["poi_sensitivity"] for b in brand_list])
    rent_tol = np.array([BRAND_PROFILES[b]["rent_tolerance"] for b in brand_list])

    # —— 人口密度：对数正态，中心度与子中心加成共同驱动 ——
    pop_mu = np.log(4500.0 + 27000.0 * centrality + 6000.0 * bonus)
    population_density = np.exp(rng.normal(pop_mu, 0.48, size=n_samples))
    population_density = np.clip(population_density, 300.0, 120000.0)

    # —— POI 数量：负二项分布，中心度 + 人口密度驱动 ——
    poi_mu = 6.0 + 330.0 * centrality + 0.55 * (population_density / 10000.0)
    poi_mu = np.clip(poi_mu, 0.5, None)
    poi_count = rng.poisson(poi_mu).astype(float)
    poi_count = np.clip(poi_count, 0.0, 1500.0)

    # —— 租金：地段溢价 + 人口密度溢价 + 随机扰动 ——
    rent_per_sqm = 240.0 + 1450.0 * centrality + 0.016 * population_density + rng.normal(
        0.0, 190.0, size=n_samples
    )
    rent_per_sqm = np.clip(rent_per_sqm, 140.0, 4500.0)

    # —— 隐含真值（0–100）——
    poi_sat = _saturate(poi_count, POI_COUNT_REFERENCE)
    pop_sat = _saturate(population_density, POP_DENSITY_REFERENCE)

    traffic_true = 100.0 * (
        0.50 * poi_sat**0.85
        + 0.30 * centrality
        + 0.20 * pop_sat
        + 0.04 * rng.normal(0.0, 1.0, size=n_samples)
    )

    population_true = 100.0 * (
        0.58 * pop_sat
        + 0.22 * aff
        + 0.12 * centrality
        + 0.08 * poi_sat
        + 0.05 * rng.normal(0.0, 1.0, size=n_samples)
    )

    # 租金得分：把租金换算成「相对于该业态承受力的租金负载」再取反，
    # 负载 = rent / (RENT_REFERENCE × rent_tolerance)，业态越能承受高租金，
    # 同样的租金对其负担越轻。
    rent_burden = np.clip(rent_per_sqm / (RENT_REFERENCE * rent_tol), 0.0, 1.2)
    rent_true = 100.0 * (
        0.66 * (1.0 - rent_burden)
        + 0.18 * pop_sat
        + 0.10 * centrality
        + 0.06 * rng.normal(0.0, 1.0, size=n_samples)
    )

    # 竞争环境得分：周边 POI 越密集、中心度越高 → 同业态竞争越激烈 → 分越低
    competition_true = 100.0 * (
        0.70 * (1.0 - np.clip(poi_sat * poi_sens, 0.0, 1.0))
        + 0.18 * (1.0 - centrality)
        + 0.12 * (1.0 - pop_sat)
        + 0.06 * rng.normal(0.0, 1.0, size=n_samples)
    )

    visibility_true = 100.0 * (
        0.45 * poi_sat**0.75
        + 0.32 * centrality
        + 0.15 * pop_sat
        + 0.08 * rng.normal(0.0, 1.0, size=n_samples)
    )

    # —— 叠加观测噪声，得到可学习的连续标签 ——
    def _noisy(values: np.ndarray, key: str) -> np.ndarray:
        """给真值叠加高斯噪声并裁剪到 0–100。

        Args:
            values: 隐含真值数组。
            key: 噪声配置键。

        Returns:
            0–100 区间的观测标签数组。
        """
        noisy = values + rng.normal(0.0, _DIMENSION_NOISE[key], size=n_samples)
        return np.clip(noisy, 0.0, 100.0)

    y_traffic = _noisy(traffic_true, "y_traffic")
    y_population = _noisy(population_true, "y_population")
    y_rent = _noisy(rent_true, "y_rent")
    y_competition = _noisy(competition_true, "y_competition")
    y_visibility = _noisy(visibility_true, "y_visibility")

    # —— 适配标签：以真值（而非含噪观测）加权后阈值化 ——
    composite = (
        0.30 * traffic_true
        + 0.20 * population_true
        + 0.20 * rent_true
        + 0.20 * competition_true
        + 0.10 * visibility_true
    )
    # 阈值 50.0：使正负样本比例接近均衡（实测约 48% / 52%，见 reports/evaluation.md）
    y_suitable = (composite >= 50.0).astype(int)

    frame = pd.DataFrame(
        {
            "location_id": np.arange(1, n_samples + 1, dtype=np.int64),
            "longitude": np.round(lng, 6),
            "latitude": np.round(lat, 6),
            "poi_count": poi_count.astype(np.int64),
            "rent_per_sqm": np.round(rent_per_sqm, 2),
            "population_density": np.round(population_density, 2),
            "brand_type": brand_list,
            "y_traffic": np.round(y_traffic, 4),
            "y_population": np.round(y_population, 4),
            "y_rent": np.round(y_rent, 4),
            "y_competition": np.round(y_competition, 4),
            "y_visibility": np.round(y_visibility, 4),
            "y_suitable": y_suitable,
            "data_source": SYNTHETIC_SOURCE,
        }
    )
    return frame


def brand_values_columns() -> List[str]:
    """返回业态特征列名（3 项系数 + 6 项 one-hot）。

    Returns:
        列名列表。
    """
    from .features import BRAND_COEFFICIENT_FEATURES, BRAND_ONEHOT_FEATURES

    return [spec.name for spec in BRAND_COEFFICIENT_FEATURES + BRAND_ONEHOT_FEATURES]


def build_training_frame(dataset: pd.DataFrame) -> pd.DataFrame:
    """把合成数据集展开为模型训练矩阵（每行一个候选点位的特征向量）。

    **训练与在线服务共用** :func:`aisspro_ai.features.compute_engineered_features`
    与 :func:`aisspro_ai.features.brand_feature_dict`，从结构上杜绝 train/serve 特征漂移。

    业态系数与 one-hot 按行各自的 brand_type 生成，与线上服务的单请求单业态
    语义一致（一个请求内共享同一业态，等价于逐行展开）。

    Args:
        dataset: :func:`generate_synthetic_dataset` 产出的原始数据集。

    Returns:
        含 :data:`~aisspro_ai.features.FEATURE_COLUMNS` 全部列、
        ``brand_type`` 与各 ``y_*`` 标签列的训练矩阵。
    """
    from .features import brand_feature_dict, compute_engineered_features

    engineered = compute_engineered_features(dataset)

    brand_frames = []
    for brand, group in dataset.groupby("brand_type", sort=False):
        values = brand_feature_dict(brand)
        block = pd.DataFrame(
            {name: float(values[name]) for name in brand_values_columns()},
            index=group.index,
        )
        brand_frames.append(block)
    brand_block = (
        pd.concat(brand_frames, axis=0) if brand_frames else pd.DataFrame(index=dataset.index)
    )

    out = pd.concat([engineered, brand_block], axis=1)
    out["brand_type"] = dataset["brand_type"]
    for target in (
        "y_traffic",
        "y_population",
        "y_rent",
        "y_competition",
        "y_visibility",
        "y_suitable",
    ):
        out[target] = dataset[target]
    out["data_source"] = dataset["data_source"]
    return out
