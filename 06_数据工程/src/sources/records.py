"""标准化记录字段规范。

各适配器共用同一套字段定义，保证：

* LIVE 模式与 FIXTURE 模式产出 **完全一致的列结构**（便于回归与比对）；
* 字段类型、必填性与下游表结构一一对应（见 ``docs/data-dictionary.md``）。
"""

from __future__ import annotations

from src.sources.base import FieldSpec

__all__ = [
    "POI_FIELD_SPECS",
    "POPULATION_FIELD_SPECS",
    "RENT_FIELD_SPECS",
    "TRANSPORT_FIELD_SPECS",
    "COMPETITOR_FIELD_SPECS",
]

#: POI 标准化字段规范
POI_FIELD_SPECS = (
    FieldSpec("poi_key", "str", True),
    FieldSpec("name", "str", True),
    FieldSpec("category", "str", True),
    FieldSpec("sub_category", "str", False, ""),
    FieldSpec("longitude", "float", True),
    FieldSpec("latitude", "float", True),
    FieldSpec("address", "str", False, ""),
    FieldSpec("source", "str", True),
    FieldSpec("data_source", "str", True),
    FieldSpec("origin_hint", "str", False, ""),
    FieldSpec("rating", "float", False, None),
    FieldSpec("review_count", "int", False, None),
    FieldSpec("business_area_sqm", "float", False, None),
    FieldSpec("tel", "str", False, None),
    FieldSpec("open_hours", "str", False, None),
    FieldSpec("snapshot_date", "str", True),
)

#: 人口密度标准化字段规范
POPULATION_FIELD_SPECS = (
    FieldSpec("district_code", "str", True),
    FieldSpec("district_name", "str", True),
    FieldSpec("longitude", "float", True),
    FieldSpec("latitude", "float", True),
    FieldSpec("population_density", "float", True),
    FieldSpec("population_total", "int", False, None),
    FieldSpec("age_0_14_pct", "float", False, None),
    FieldSpec("age_15_64_pct", "float", False, None),
    FieldSpec("age_65_plus_pct", "float", False, None),
    FieldSpec("avg_annual_income_yuan", "int", False, None),
    FieldSpec("consumer_power_index", "float", False, None),
    FieldSpec("data_year", "int", True),
    FieldSpec("source", "str", True),
    FieldSpec("data_source", "str", True),
    FieldSpec("snapshot_date", "str", True),
)

#: 租金样本标准化字段规范
RENT_FIELD_SPECS = (
    FieldSpec("area_name", "str", True),
    FieldSpec("longitude", "float", True),
    FieldSpec("latitude", "float", True),
    FieldSpec("rent_per_sqm", "float", True),
    FieldSpec("property_type", "str", True),
    FieldSpec("floor_level", "str", False, ""),
    FieldSpec("area_sqm", "float", False, None),
    FieldSpec("data_month", "str", True),
    FieldSpec("source", "str", True),
    FieldSpec("data_source", "str", True),
    FieldSpec("snapshot_date", "str", True),
)

#: 交通站点标准化字段规范
TRANSPORT_FIELD_SPECS = (
    FieldSpec("station_key", "str", True),
    FieldSpec("station_name", "str", True),
    FieldSpec("station_type", "str", True),
    FieldSpec("line_name", "str", False, ""),
    FieldSpec("longitude", "float", True),
    FieldSpec("latitude", "float", True),
    FieldSpec("daily_passenger_flow", "int", False, None),
    FieldSpec("exit_count", "int", False, None),
    FieldSpec("service_hours", "str", False, ""),
    FieldSpec("source", "str", True),
    FieldSpec("data_source", "str", True),
    FieldSpec("snapshot_date", "str", True),
)

#: 竞品门店标准化字段规范
COMPETITOR_FIELD_SPECS = (
    FieldSpec("competitor_key", "str", True),
    FieldSpec("brand_name", "str", True),
    FieldSpec("brand_type", "str", True),
    FieldSpec("store_name", "str", True),
    FieldSpec("category", "str", True),
    FieldSpec("longitude", "float", True),
    FieldSpec("latitude", "float", True),
    FieldSpec("rating", "float", False, None),
    FieldSpec("review_count", "int", False, None),
    FieldSpec("estimated_daily_traffic", "int", False, None),
    FieldSpec("avg_order_value_yuan", "float", False, None),
    FieldSpec("business_area_sqm", "float", False, None),
    FieldSpec("source", "str", True),
    FieldSpec("data_source", "str", True),
    FieldSpec("snapshot_date", "str", True),
)
