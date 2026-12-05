"""竞品门店数据适配器（US-030 / US-031）。

LIVE 模式
    以竞品品牌名单为关键词，聚合高德 / 百度 POI 采集结果，得到竞品门店；
    密钥来自 ``AMAP_API_KEY`` 或 ``BAIDU_API_KEY``。

FIXTURE 模式
    自动回退 ``data/fixtures/competitors.csv``。

口径说明
--------
* 竞品 = 同业态（默认「餐饮」）的目标品牌门店集合；
* ``estimated_daily_traffic`` / ``avg_order_value_yuan`` 为 **估算指标**，
  LIVE 模式下由评论数与评分推算，仅用于评分模型的相对比较，不可作为经营事实。
"""

from __future__ import annotations

from typing import Any, Dict, List, Sequence

from src.contracts import BRAND_CATEGORY_MAPPING, normalize_brand_type, normalize_category
from src.coords import bd09_to_wgs84, gcj02_to_wgs84
from src.sources.base import (
    FixtureBackedAdapter,
    SourceAdapter,
    SourceUnavailableError,
    apply_spec,
    json_schema_from_specs,
)
from src.sources.records import COMPETITOR_FIELD_SPECS

__all__ = ["CompetitorAdapter", "DEFAULT_COMPETITOR_BRANDS"]

#: 默认竞品品牌名单（合成口径，真实名单需甲方提供）
DEFAULT_COMPETITOR_BRANDS: Sequence[str] = (
    "合成餐饮A",
    "合成餐饮B",
    "合成咖啡",
    "合成便利店",
    "合成服饰",
    "合成健身",
)

#: 竞品分类关键词 -> 统一业态
CATEGORY_KEYWORDS = {
    "餐饮": ("餐饮", "餐厅", "饭店", "小吃", "火锅", "烧烤", "快餐", "茶饮", "咖啡", "烘焙"),
    "零售": ("超市", "便利店", "商场", "购物", "专卖"),
    "服务": ("美容", "美发", "洗浴", "酒店", "旅行社"),
}


class CompetitorAdapter(FixtureBackedAdapter):
    """竞品门店适配器。"""

    key = "competitor"
    display_name = "竞品门店数据"
    env_var = "AMAP_API_KEY"
    source_code = "AMAP"
    record_kind = "competitor"
    fixture_filename = "competitors.csv"

    def __init__(
        self,
        settings: Any = None,
        fixture_dir: Any = None,
        poi_adapters: Sequence[SourceAdapter] = (),
    ) -> None:
        """初始化竞品适配器。

        Args:
            settings: 配置快照。
            fixture_dir: fixture 目录。
            poi_adapters: LIVE 模式下复用的 POI 适配器（高德 / 百度）。
        """
        super().__init__(settings=settings, fixture_dir=fixture_dir)
        self._poi_adapters = list(poi_adapters)

    def available(self) -> bool:
        """是否具备 LIVE 能力。"""
        if self._poi_adapters:
            return any(adapter.available() for adapter in self._poi_adapters)
        return bool(self._secret("AMAP_API_KEY") or self._secret("BAIDU_API_KEY"))

    def fetch(self, **kwargs: Any) -> List[Dict[str, Any]]:
        """抓取竞品门店。

        Args:
            **kwargs: ``longitude`` / ``latitude`` / ``radius_m`` / ``brand_type``。

        Returns:
            LIVE 模式返回竞品原始记录；FIXTURE 模式返回合成记录列表。
        """
        if not self.available():
            return self.load_fixture()

        radius_m = int(kwargs.get("radius_m", 3000))
        brand_type = kwargs.get("brand_type") or "餐饮"
        keywords = CATEGORY_KEYWORDS.get(brand_type, CATEGORY_KEYWORDS["餐饮"])
        collected: List[Dict[str, Any]] = []
        for adapter in self._poi_adapters:
            if not adapter.available():
                continue
            try:
                records = adapter.fetch_normalized(
                    longitude=kwargs.get("longitude", 121.4737),
                    latitude=kwargs.get("latitude", 31.2304),
                    radius_m=radius_m,
                    category=brand_type,
                )
            except SourceUnavailableError:
                continue
            for record in records:
                if any(keyword in record.get("sub_category", "") for keyword in keywords):
                    collected.append(record)
        if not collected:
            raise SourceUnavailableError("竞品采集未获得任何记录")
        return collected

    def normalize(self, raw: Any) -> List[Dict[str, Any]]:
        """标准化竞品门店记录。

        Args:
            raw: :meth:`fetch` 的返回值。

        Returns:
            标准化竞品记录列表。
        """
        if not self.available():
            records = []
            for row in raw or []:
                record = dict(row)
                record["source"] = "FIXTURE"
                record["data_source"] = "FIXTURE"
                record["brand_type"] = normalize_brand_type(record.get("brand_type", ""))
                record["category"] = normalize_category(record.get("category", ""))
                records.append(apply_spec(record, COMPETITOR_FIELD_SPECS))
            return records

        records: List[Dict[str, Any]] = []
        for item in raw or []:
            sub_category = str(item.get("sub_category") or "")
            brand_name = sub_category.split(";")[0] if sub_category else "未知品牌"
            store_name = str(item.get("name") or "")
            brand_type = normalize_brand_type(sub_category)
            records.append(
                apply_spec(
                    {
                        "competitor_key": str(item.get("poi_key") or ""),
                        "brand_name": brand_name,
                        "brand_type": brand_type,
                        "store_name": store_name,
                        "category": BRAND_CATEGORY_MAPPING.get(
                            brand_type, normalize_category(sub_category)
                        ),
                        "longitude": item.get("longitude"),
                        "latitude": item.get("latitude"),
                        "rating": item.get("rating"),
                        "review_count": item.get("review_count"),
                        "estimated_daily_traffic": self._estimate_traffic(item),
                        "avg_order_value_yuan": item.get("avg_order_value_yuan"),
                        "business_area_sqm": item.get("business_area_sqm"),
                        "source": item.get("source", "AMAP"),
                        "data_source": "LIVE",
                        "snapshot_date": self._settings.fixture_snapshot_date,
                    },
                    COMPETITOR_FIELD_SPECS,
                )
            )
        return records

    def schema(self) -> Dict[str, Any]:
        """返回标准化竞品记录的 JSON Schema。"""
        return json_schema_from_specs(
            COMPETITOR_FIELD_SPECS,
            title="AISSPRO 竞品门店标准化记录",
            description="竞品品牌、门店坐标、评分评论与估算客流",
            source="AMAP / BAIDU / FIXTURE",
        )

    @staticmethod
    def _estimate_traffic(record: Dict[str, Any]) -> int:
        """依据评论数与评分粗略估算日均客流（仅用于相对比较）。"""
        review_count = record.get("review_count") or 0
        rating = record.get("rating") or 3.5
        try:
            return int(max(0, review_count / 30.0 * (rating / 3.5)))
        except (TypeError, ValueError):
            return 0

    def _bd09_to_wgs(self, lon: float, lat: float) -> Any:
        """BD-09 -> WGS84（供子类复用）。"""
        return bd09_to_wgs84(lon, lat)

    def _gcj02_to_wgs(self, lon: float, lat: float) -> Any:
        """GCJ-02 -> WGS84（供子类复用）。"""
        return gcj02_to_wgs84(lon, lat)
