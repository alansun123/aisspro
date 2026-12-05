"""百度地图 POI 适配器（US-010）。

LIVE 模式
    调用百度地图开放平台 ``/place/v2/around``（周边检索），密钥来自 ``BAIDU_API_KEY``。
    百度返回 **BD-09** 坐标，标准化时先转 GCJ-02 再转 **WGS84**。

FIXTURE 模式
    未配置 ``BAIDU_API_KEY`` 时自动回退 ``data/fixtures/pois.csv`` 中
    ``origin_hint == 'BAIDU'`` 的合成记录。

.. warning::
   与高德适配器一致，本迭代未获得 API Key，LIVE 分支尚未真实环境验证。
"""

from __future__ import annotations

from typing import Any, Dict, List

from src.contracts import normalize_category
from src.coords import bd09_to_wgs84
from src.sources.base import (
    FixtureBackedAdapter,
    SourceUnavailableError,
    apply_spec,
    json_schema_from_specs,
)
from src.sources.records import POI_FIELD_SPECS

__all__ = ["BaiduPoiAdapter"]

#: 默认检索中心（上海人民广场）
DEFAULT_LONGITUDE = 121.4737
DEFAULT_LATITUDE = 31.2304


class BaiduPoiAdapter(FixtureBackedAdapter):
    """百度地图 POI 适配器。"""

    key = "baidu_poi"
    display_name = "百度地图 POI"
    env_var = "BAIDU_API_KEY"
    source_code = "BAIDU"
    record_kind = "poi"
    fixture_filename = "pois.csv"
    api_url = "https://api.map.baidu.com/place/v2/around"

    def available(self) -> bool:
        """是否配置了百度密钥。"""
        return bool(self._secret(self.env_var))

    def fetch(self, **kwargs: Any) -> List[Dict[str, Any]]:
        """抓取 POI。

        Args:
            **kwargs: ``longitude`` / ``latitude`` / ``radius_m`` / ``category`` / ``page``。

        Returns:
            LIVE 模式返回百度原始结果列表；FIXTURE 模式返回合成记录列表。
        """
        if not self.available():
            return self._fixture_rows()

        longitude = float(kwargs.get("longitude", DEFAULT_LONGITUDE))
        latitude = float(kwargs.get("latitude", DEFAULT_LATITUDE))
        radius_m = int(kwargs.get("radius_m", 1000))
        category = kwargs.get("category") or "生活服务"
        page = int(kwargs.get("page", 1))

        params = {
            "query": category,
            "location": f"{latitude},{longitude}",
            "radius": min(radius_m, 10000),
            "radius_type": 1,
            "output": "json",
            "scope": 2,
            "page_size": 20,
            "page_num": page,
            "ak": self._secret(self.env_var),
        }
        payload = self._http_get(params)
        if int(payload.get("status", -1)) != 0:
            raise SourceUnavailableError(f"百度 POI 接口返回异常: {payload.get('message')}")
        result = payload.get("result") or {}
        return list(result.get("results") or [])

    def normalize(self, raw: Any) -> List[Dict[str, Any]]:
        """标准化百度 POI（含 BD-09 -> WGS84 纠偏）。

        Args:
            raw: :meth:`fetch` 的返回值。

        Returns:
            标准化 POI 记录列表。
        """
        if not self.available():
            records = []
            for row in raw or []:
                record = dict(row)
                record["source"] = "FIXTURE"
                record["data_source"] = "FIXTURE"
                record["category"] = normalize_category(record.get("category", ""))
                records.append(apply_spec(record, POI_FIELD_SPECS))
            return records

        records: List[Dict[str, Any]] = []
        for item in raw or []:
            location = item.get("location") or {}
            detail = item.get("detail_info") or {}
            raw_lat = location.get("lat")
            raw_lon = location.get("lng")
            if raw_lat is None or raw_lon is None:
                continue
            lon, lat = bd09_to_wgs84(float(raw_lon), float(raw_lat))
            record = {
                "poi_key": str(item.get("uid") or ""),
                "name": str(item.get("name") or ""),
                "category": normalize_category(str(item.get("tag") or "")),
                "sub_category": str(item.get("tag") or ""),
                "longitude": lon,
                "latitude": lat,
                "address": str(item.get("address") or ""),
                "source": "BAIDU",
                "data_source": "LIVE",
                "origin_hint": "",
                "rating": detail.get("overall_rating"),
                "review_count": detail.get("comment_num"),
                "business_area_sqm": detail.get("area"),
                "tel": detail.get("telephone"),
                "open_hours": detail.get("open_time"),
                "snapshot_date": self._settings.fixture_snapshot_date,
            }
            if not record["poi_key"] or not record["name"]:
                continue
            records.append(apply_spec(record, POI_FIELD_SPECS))
        return records

    def schema(self) -> Dict[str, Any]:
        """返回标准化 POI 的 JSON Schema。"""
        return json_schema_from_specs(
            POI_FIELD_SPECS,
            title="AISSPRO POI 标准化记录（百度）",
            description="统一业态、WGS84 坐标、含 data_source 真实性标识",
            source="BAIDU / FIXTURE",
        )

    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------
    def _fixture_rows(self) -> List[Dict[str, Any]]:
        """读取 fixture 中模拟百度口径的记录。"""
        return [row for row in self.load_fixture() if row.get("origin_hint") == "BAIDU"]

    def _http_get(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """发起百度 HTTP GET 请求。

        Args:
            params: 查询参数。

        Returns:
            解析后的 JSON 字典。

        Raises:
            SourceUnavailableError: 网络异常或响应非法。
        """
        import requests

        try:
            response = requests.get(
                self.api_url,
                params=params,
                timeout=self._settings.request_timeout_seconds,
            )
            response.raise_for_status()
            return response.json()
        except Exception as exc:  # noqa: BLE001 - 统一转换为数据源异常
            raise SourceUnavailableError(f"百度 POI 请求失败: {exc}") from exc
