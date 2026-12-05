"""数据契约公共枚举与取值域。

本模块是 **看板冻结契约** 的代码化表达，与 ``docs/data-dictionary.md``、
``schemas/*.json``、``db/ddl/*.sql`` 三者保持一致。任何枚举变更都必须先在
``00_项目管理/03_协同看板.md`` 记录变更原因与影响面，再同步四处。
"""

from __future__ import annotations

from typing import Dict, Tuple

__all__ = [
    "POI_CATEGORIES",
    "BRAND_TYPES",
    "RISK_LEVELS",
    "STATION_TYPES",
    "DATA_SOURCES",
    "CATEGORY_ALIASES",
    "BRAND_CATEGORY_MAPPING",
    "normalize_category",
    "normalize_brand_type",
    "normalize_station_type",
]

#: 统一一级业态（``pois.category`` 取值域）
POI_CATEGORIES: Tuple[str, ...] = (
    "餐饮",
    "零售",
    "医疗",
    "教育",
    "交通",
    "办公",
    "休闲娱乐",
    "居住",
)

#: 品牌业态（``locations.brand_type`` / ``competitors.brand_type`` 取值域）
#: 看板裁决：6 值（枚举归属 A3，A4 维护 schema JSON，A2 建 CHECK 约束）
BRAND_TYPES: Tuple[str, ...] = ("餐饮", "零售", "咖啡", "便利店", "服饰", "健身")

#: 风险等级（``location_scores.risk_level`` 取值域）
RISK_LEVELS: Tuple[str, ...] = ("LOW", "MEDIUM", "HIGH")

#: 交通设施类型（``transport_stations.station_type`` 取值域）
STATION_TYPES: Tuple[str, ...] = ("地铁", "公交", "停车场")

#: 数据来源系统（``pois.source`` 等字段取值域）
DATA_SOURCES: Tuple[str, ...] = ("AMAP", "BAIDU", "NBS", "FIXTURE")

#: 各源系统原始业态到统一一级业态的映射（适配器归一化时使用）
CATEGORY_ALIASES: Dict[str, Tuple[str, ...]] = {
    "餐饮": ("餐饮服务", "餐饮", "food", "美食"),
    "零售": ("购物", "零售", "shopping", "商场", "便利店", "购物中心"),
    "医疗": ("医疗", "医院", "诊所", "药店", "medical"),
    "教育": ("教育", "学校", "幼儿园", "培训机构", "education"),
    "交通": ("交通", "地铁", "公交", "停车场", "火车站", "transport"),
    "办公": ("办公", "写字楼", "商务楼", "办公楼", "office"),
    "休闲娱乐": ("休闲娱乐", "娱乐", "运动", "酒店", "影城", "酒吧", "leisure"),
    "居住": ("居住", "住宅", "小区", "公寓", "residential"),
}


#: 品牌业态（6 值）到 POI 一级业态（8 值）的映射
#: 两个枚举 **相互独立**：brand_type 描述品牌业务线，category 描述点位业态。
BRAND_CATEGORY_MAPPING: Dict[str, str] = {
    "餐饮": "餐饮",
    "咖啡": "餐饮",
    "零售": "零售",
    "便利店": "零售",
    "服饰": "零售",
    "健身": "休闲娱乐",
}


def normalize_category(raw: str) -> str:
    """将各源系统原始业态归一化为统一一级业态。

    Args:
        raw: 原始业态名称（高德 ``type`` / 百度 ``tag`` 等）。

    Returns:
        :data:`POI_CATEGORIES` 中的一项；无法识别时返回 ``"零售"``。
    """
    if not raw:
        return "零售"
    text = str(raw).strip()
    for category, aliases in CATEGORY_ALIASES.items():
        if text == category or text in aliases:
            return category
    for category, aliases in CATEGORY_ALIASES.items():
        if any(alias and alias in text for alias in aliases):
            return category
    return "零售"


def normalize_brand_type(raw: str) -> str:
    """将品牌业态归一化为 :data:`BRAND_TYPES` 中的一项。

    归一化规则（看板裁决：6 值枚举）：
    * 精确命中优先；
    * 咖啡 / 茶饮 / 烘焙 -> ``咖啡``；
    * 便利店 / 超市 / 便利 -> ``便利店``；
    * 服饰 / 服装 / 鞋包 -> ``服饰``；
    * 健身 / 运动 / 游泳 -> ``健身``；
    * 其余餐饮类 -> ``餐饮``，零售类 -> ``零售``；
    * 无法识别 -> ``零售``。

    Args:
        raw: 原始业态名称。

    Returns:
        ``餐饮`` / ``零售`` / ``咖啡`` / ``便利店`` / ``服饰`` / ``健身``。
    """
    if not raw:
        return "零售"
    text = str(raw).strip()
    for brand_type in BRAND_TYPES:
        if text == brand_type:
            return brand_type
    if any(keyword in text for keyword in ("咖啡", "茶饮", "烘焙", "coffee")):
        return "咖啡"
    if any(keyword in text for keyword in ("便利店", "便利", "超市", "小卖")):
        return "便利店"
    if any(keyword in text for keyword in ("服饰", "服装", "鞋包", "女装")):
        return "服饰"
    if any(keyword in text for keyword in ("健身", "运动", "游泳", "瑜伽")):
        return "健身"
    if any(keyword in text for keyword in ("餐", "饭店", "小吃", "food")):
        return "餐饮"
    if any(keyword in text for keyword in ("零售", "购", "专卖", "retail")):
        return "零售"
    return "零售"


def normalize_station_type(raw: str) -> str:
    """将交通设施类型归一化为 :data:`STATION_TYPES` 中的一项。

    Args:
        raw: 原始设施类型。

    Returns:
        ``"地铁"`` / ``"公交"`` / ``"停车场"``；无法识别时返回 ``"公交"``。
    """
    if not raw:
        return "公交"
    text = str(raw).strip()
    for station_type in STATION_TYPES:
        if text == station_type:
            return station_type
    if "地铁" in text or "轨道" in text or "metro" in text.lower():
        return "地铁"
    if "停" in text or "park" in text.lower():
        return "停车场"
    return "公交"
