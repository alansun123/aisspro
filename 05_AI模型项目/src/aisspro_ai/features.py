"""
特征工程模块（V2 · AI 切片）。

职责：把候选点位的原始属性
``location_id / longitude / latitude / poi_count / rent_per_sqm / population_density``
转换为模型可用的特征矩阵，并定义 5 个评分维度的注册表。

设计要点
--------
1. **结构可扩展**：当前 12 项工程化特征（``ENGINEERED_FEATURES``）+ 3 项业态系数
   + 6 项业态 one-hot，模型输入列由 ``FEATURE_COLUMNS`` 统一声明，
   新增特征只需在 ``ENGINEERED_FEATURES`` 中追加一项。
2. **维度可扩展**：``DIMENSIONS`` 为有序注册表，训练 / 评估 / 服务三层共用，
   新增第 6~12 个维度只需追加一条 ``DimensionSpec`` 并在合成数据中提供对应目标列。
3. **无 GDAL 依赖**：空间聚合（半径内 POI 计数等）由 @DataEngineer 的
   ``GET /api/v1/data/poi`` 提供，AI 侧只用轻量 haversine 计算到市中心的距离，
   避免引入 GeoPandas/GDAL 的构建成本。

**数据真实性声明**：本模块不产生业务数据；训练数据为 SYNTHETIC DATA。
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------------------
# 地理常量
# --------------------------------------------------------------------------------------

#: 上海市中心（人民广场）参考坐标，用于 centrality_index 计算
CITY_CENTER_LON = 121.4737
CITY_CENTER_LAT = 31.2304

#: 地球平均半径（km）
EARTH_RADIUS_KM = 6371.0088

#: 人口密度归一化参考上限（人/km²），用于 sat() 饱和函数
POP_DENSITY_REFERENCE = 45000.0

#: POI 数量归一化参考上限
POI_COUNT_REFERENCE = 180.0

#: 租金归一化参考上限（元/㎡/月）。
#: 取值贴近合成租金分布的 p95（约 2100），保证租金维度的信号不被过度压缩。
RENT_REFERENCE = 2400.0


def _saturate(value: np.ndarray, reference: float) -> np.ndarray:
    """把非负数值压缩到 [0, 1] 区间。

    Args:
        value: 待压缩的数值数组。
        reference: 饱和参考上限，达到该值时输出 1.0。

    Returns:
        形状与输入一致的 [0, 1] 浮点数组。
    """
    clipped = np.clip(np.asarray(value, dtype=float), 0.0, reference)
    return clipped / reference


def haversine_km(lng: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """计算经纬度到市中心的球面距离（km）。

    Args:
        lng: 经度数组（度）。
        lat: 纬度数组（度）。

    Returns:
        距离数组，单位公里。
    """
    lng_arr = np.asarray(lng, dtype=float)
    lat_arr = np.asarray(lat, dtype=float)
    d_lat = np.radians(lat_arr - CITY_CENTER_LAT)
    d_lng = np.radians(lng_arr - CITY_CENTER_LON)
    lat1 = np.radians(CITY_CENTER_LAT)
    lat2 = np.radians(lat_arr)
    a = np.sin(d_lat / 2.0) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(d_lng / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


# --------------------------------------------------------------------------------------
# 业态（brand_type）系数
# --------------------------------------------------------------------------------------

#: 已知业态及其三项经营系数
#: - population_affinity: 客群匹配权重（该业态对人口密度的敏感度）
#: - poi_sensitivity:     对周边 POI 密度的敏感度（竞争与曝光的来源）
#: - rent_tolerance:      租金承受力（越高代表对高租金越宽容，得分随租金下降越平缓）
BRAND_PROFILES: Dict[str, Dict[str, float]] = {
    "餐饮": {"population_affinity": 0.90, "poi_sensitivity": 1.10, "rent_tolerance": 0.85},
    "零售": {"population_affinity": 0.80, "poi_sensitivity": 1.05, "rent_tolerance": 0.95},
    "咖啡": {"population_affinity": 0.85, "poi_sensitivity": 0.95, "rent_tolerance": 0.80},
    "便利店": {"population_affinity": 0.95, "poi_sensitivity": 0.70, "rent_tolerance": 1.05},
    "服饰": {"population_affinity": 0.75, "poi_sensitivity": 1.00, "rent_tolerance": 0.90},
    "健身": {"population_affinity": 0.70, "poi_sensitivity": 0.80, "rent_tolerance": 1.00},
}

#: 未识别业态使用的兜底系数
UNKNOWN_BRAND_PROFILE = {
    "population_affinity": 0.80,
    "poi_sensitivity": 1.00,
    "rent_tolerance": 0.90,
}

#: one-hot 使用的业态顺序（顺序即列顺序，调整会改变模型输入结构，需重新训练）
BRAND_CATEGORIES: Tuple[str, ...] = (
    "餐饮",
    "零售",
    "咖啡",
    "便利店",
    "服饰",
    "健身",
)


def brand_profile(brand_type: Optional[str]) -> Dict[str, float]:
    """返回指定业态的经营系数，未识别业态回退到默认系数。

    Args:
        brand_type: 业态名称，可为空。

    Returns:
        含 population_affinity / poi_sensitivity / rent_tolerance 的字典。
    """
    if brand_type and brand_type in BRAND_PROFILES:
        return dict(BRAND_PROFILES[brand_type])
    return dict(UNKNOWN_BRAND_PROFILE)


# --------------------------------------------------------------------------------------
# 特征规格
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FeatureSpec:
    """单项工程化特征的规格说明。"""

    name: str
    label: str
    description: str
    source: str = "engineered"


@dataclass(frozen=True)
class DimensionSpec:
    """单个评分维度的规格说明。"""

    code: str
    label: str
    target_column: str
    description: str


#: 12 项工程化特征（结构可扩展到 8–12 项，当前已用满 12 项）
ENGINEERED_FEATURES: Tuple[FeatureSpec, ...] = (
    FeatureSpec("poi_count", "POI 数量", "半径内 POI 原始计数", "raw"),
    FeatureSpec("rent_per_sqm", "每平米租金", "候选点租金（元/㎡/月）", "raw"),
    FeatureSpec("population_density", "人口密度", "周边人口密度（人/km²）", "raw"),
    FeatureSpec("longitude", "经度", "候选点经度", "raw"),
    FeatureSpec("latitude", "纬度", "候选点纬度", "raw"),
    FeatureSpec("dist_center_km", "距市中心距离", "到人民广场的球面距离（km）", "engineered"),
    FeatureSpec("centrality_index", "地段中心度", "exp(-距离/6km) 归一化到 [0,1]", "engineered"),
    FeatureSpec("log_poi_count", "POI 对数", "log1p(poi_count)，压缩长尾", "engineered"),
    FeatureSpec(
        "log_population_density", "人口密度对数", "log1p(population_density)", "engineered"
    ),
    FeatureSpec(
        "poi_per_10k_pop",
        "人均 POI 密度",
        "poi_count / (人口密度/万)，衡量商业供给相对客群的密度",
        "engineered",
    ),
    FeatureSpec(
        "rent_per_10k_pop",
        "人均租金负载",
        "rent_per_sqm / (人口密度/万)，衡量租金相对客群的性价比",
        "engineered",
    ),
    FeatureSpec(
        "rent_vs_centrality",
        "租金地段匹配度",
        "rent_per_sqm / (中心度 × 参考租金)，衡量地段溢价是否合理",
        "engineered",
    ),
)

#: 业态系数列（3 项）
BRAND_COEFFICIENT_FEATURES: Tuple[FeatureSpec, ...] = (
    FeatureSpec("brand_population_affinity", "业态客群敏感度", "业态对人口密度的敏感系数"),
    FeatureSpec("brand_poi_sensitivity", "业态 POI 敏感度", "业态对周边 POI 密度的敏感系数"),
    FeatureSpec("brand_rent_tolerance", "业态租金承受力", "业态对高租金的承受系数"),
)


def _one_hot_feature(cat: str) -> FeatureSpec:
    """构造单个业态 one-hot 特征的规格说明。

    Args:
        cat: 业态名称。

    Returns:
        对应的 FeatureSpec。
    """
    return FeatureSpec(f"brand_is_{cat}", f"业态-{cat}", f"业态 one-hot 指示位：{cat}")


#: 业态 one-hot 列（6 项）
BRAND_ONEHOT_FEATURES: Tuple[FeatureSpec, ...] = tuple(
    _one_hot_feature(cat) for cat in BRAND_CATEGORIES
)

#: 模型输入列顺序（训练与服务必须严格一致）
FEATURE_COLUMNS: Tuple[str, ...] = (
    tuple(spec.name for spec in ENGINEERED_FEATURES)
    + tuple(spec.name for spec in BRAND_COEFFICIENT_FEATURES)
    + tuple(spec.name for spec in BRAND_ONEHOT_FEATURES)
)

#: 全部特征规格（用于文档与 metadata）
ALL_FEATURE_SPECS: Tuple[FeatureSpec, ...] = (
    ENGINEERED_FEATURES + BRAND_COEFFICIENT_FEATURES + BRAND_ONEHOT_FEATURES
)


# --------------------------------------------------------------------------------------
# 评分维度注册表
# --------------------------------------------------------------------------------------

#: 5 个评分维度（可扩展至 8–12 项）
DIMENSIONS: Tuple[DimensionSpec, ...] = (
    DimensionSpec("traffic", "人流量", "y_traffic", "周边人流与到访转化潜力"),
    DimensionSpec("population", "客群匹配度", "y_population", "目标客群规模与业态匹配度"),
    DimensionSpec("rent", "租金性价比", "y_rent", "租金水平相对客群与预算的性价比"),
    DimensionSpec(
        "competition", "竞争环境", "y_competition", "周边同业态竞争激烈程度（越宽松分越高）"
    ),
    DimensionSpec("visibility", "可视性与可达性", "y_visibility", "曝光度与到达便利度"),
)

#: 维度 code 顺序
DIMENSION_CODES: Tuple[str, ...] = tuple(spec.code for spec in DIMENSIONS)

#: 维度 code → 中文标签
DIMENSION_LABELS: Dict[str, str] = {spec.code: spec.label for spec in DIMENSIONS}

#: 默认权重（与协同看板示例一致，总和为 1.0）
DEFAULT_WEIGHTS: Dict[str, float] = {
    "traffic": 0.30,
    "population": 0.20,
    "rent": 0.20,
    "competition": 0.20,
    "visibility": 0.10,
}


# --------------------------------------------------------------------------------------
# 特征构建
# --------------------------------------------------------------------------------------


def compute_engineered_features(raw: pd.DataFrame) -> pd.DataFrame:
    """把原始属性表转换为 12 项工程化特征。

    训练与在线服务**共用本函数**，从结构上保证 train/serve 特征一致。

    Args:
        raw: 含 longitude / latitude / poi_count / rent_per_sqm / population_density 的表。

    Returns:
        含 12 项工程化特征的 DataFrame，索引与入参一致。
    """
    out = pd.DataFrame(index=raw.index)
    out["poi_count"] = raw["poi_count"].astype(float)
    out["rent_per_sqm"] = raw["rent_per_sqm"].astype(float)
    out["population_density"] = raw["population_density"].astype(float)
    out["longitude"] = raw["longitude"].astype(float)
    out["latitude"] = raw["latitude"].astype(float)

    dist_center = haversine_km(out["longitude"].to_numpy(), out["latitude"].to_numpy())
    out["dist_center_km"] = dist_center
    out["centrality_index"] = np.exp(-dist_center / 6.0)
    out["log_poi_count"] = np.log1p(out["poi_count"].to_numpy())
    out["log_population_density"] = np.log1p(out["population_density"].to_numpy())

    pop_10k = np.maximum(out["population_density"].to_numpy() / 10000.0, 1e-6)
    out["poi_per_10k_pop"] = out["poi_count"].to_numpy() / pop_10k
    out["rent_per_10k_pop"] = out["rent_per_sqm"].to_numpy() / pop_10k
    out["rent_vs_centrality"] = out["rent_per_sqm"].to_numpy() / (
        np.maximum(out["centrality_index"].to_numpy(), 1e-3) * RENT_REFERENCE
    )
    return out


def brand_feature_dict(brand_type: Optional[str]) -> Dict[str, float]:
    """生成业态相关特征（3 项系数 + 6 项 one-hot）。

    Args:
        brand_type: 业态名称，可为空。

    Returns:
        键为业态特征名、值为数值的字典。
    """
    profile = brand_profile(brand_type)
    values: Dict[str, float] = {
        "brand_population_affinity": profile["population_affinity"],
        "brand_poi_sensitivity": profile["poi_sensitivity"],
        "brand_rent_tolerance": profile["rent_tolerance"],
    }
    normalized = brand_type if brand_type in BRAND_CATEGORIES else None
    for cat in BRAND_CATEGORIES:
        values[f"brand_is_{cat}"] = 1.0 if normalized == cat else 0.0
    return values


def build_feature_frame(
    candidates: Sequence[Dict[str, float]],
    brand_type: Optional[str] = None,
) -> pd.DataFrame:
    """把候选点位原始属性转换为模型特征矩阵。

    Args:
        candidates: 候选点位字典序列，键须包含 location_id / longitude / latitude /
            poi_count / rent_per_sqm / population_density。
        brand_type: 业态名称，用于生成业态系数与 one-hot 列；为空或未知时使用兜底系数。

    Returns:
        特征矩阵，列为 :data:`FEATURE_COLUMNS`，行顺序与入参一致。
    """
    if not candidates:
        raise ValueError("candidates 不能为空")

    frame = pd.DataFrame(list(candidates))
    required = {
        "location_id",
        "longitude",
        "latitude",
        "poi_count",
        "rent_per_sqm",
        "population_density",
    }
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"候选点位缺少必要字段: {sorted(missing)}")

    out = compute_engineered_features(frame)
    out.insert(0, "location_id", frame["location_id"].astype("int64"))

    brand_values = brand_feature_dict(brand_type)
    for name in (spec.name for spec in BRAND_COEFFICIENT_FEATURES + BRAND_ONEHOT_FEATURES):
        out[name] = brand_values[name]

    return out[list(FEATURE_COLUMNS)]


def feature_spec_as_dicts() -> List[Dict[str, str]]:
    """导出特征规格为可 JSON 序列化的字典列表。

    Returns:
        每项含 name / label / description / source 的字典列表。
    """
    return [
        {
            "name": spec.name,
            "label": spec.label,
            "description": spec.description,
            "source": spec.source,
        }
        for spec in ALL_FEATURE_SPECS
    ]


def dimension_spec_as_dicts() -> List[Dict[str, str]]:
    """导出评分维度注册表为可 JSON 序列化的字典列表。

    Returns:
        每项含 code / label / target_column / description 的字典列表。
    """
    return [
        {
            "code": spec.code,
            "label": spec.label,
            "target_column": spec.target_column,
            "description": spec.description,
        }
        for spec in DIMENSIONS
    ]


def saturation_helper() -> Dict[str, float]:
    """返回归一化参考常量，供合成数据生成与模型训练共用。

    Returns:
        键为参考名、值为参考数值的字典。
    """
    return {
        "population_density": POP_DENSITY_REFERENCE,
        "poi_count": POI_COUNT_REFERENCE,
        "rent_per_sqm": RENT_REFERENCE,
    }
