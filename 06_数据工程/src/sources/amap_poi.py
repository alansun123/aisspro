"""高德地图 POI 适配器（US-010）。

LIVE 模式
    调用高德 Web 服务 ``/v3/place/around``（周边检索），密钥来自 ``AMAP_API_KEY``。
    高德返回 **GCJ-02** 坐标，标准化时统一纠偏为 **WGS84** 后落库。

FIXTURE 模式
    未配置 ``AMAP_API_KEY`` 时自动回退 ``data/fixtures/pois.csv`` 中
    ``origin_hint == 'AMAP'`` 的合成记录，产出带 ``data_source=FIXTURE``。

.. warning::
   LIVE 路径依赖高德开放平台的真实返回结构，本迭代 **未获得 API Key**，
   因此 LIVE 分支尚未在真实环境验证；FIXTURE 分支为已验证路径。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.contracts import normalize_category
from src.coords import gcj02_to_wgs84
from src.sources.base import (
    FixtureBackedAdapter,
    SourceUnavailableError,
    apply_spec,
    json_schema_from_specs,
)
from src.sources.records import POI_FIELD_SPECS

__all__ = ["AmapPoiAdapter"]

#: 默认检索中心（上海人民广场，与看板接口示例坐标一致）
DEFAULT_LONGITUDE = 121.4737
DEFAULT_LATITUDE = 31.2304
#: 高德周边检索最大半径（米），高德上限 5000
MAX_RADIUS_M = 5000


class AmapPoiAdapter(FixtureBackedAdapter):
    """高德地图 POI 适配器。"""

    key = "amap_poi"
    display_name = "高德地图 POI"
    env_var = "AMAP_API_KEY"
    source_code = "AMAP"
    record_kind = "poi"
    fixture_filename = "pois.csv"
    api_url = "https://restapi.amap.com/v3/place/around"

    def available(self) -> bool:
        """是否配置了高德密钥。"""
        return bool(self._secret(self.env_var))

    def fetch(self, **kwargs: Any) -> List[Dict[str, Any]]:
        """抓取 POI。

        Args:
            **kwargs: ``longitude`` / ``latitude`` / ``radius_m`` / ``category`` / ``page``。

        Returns:
            LIVE 模式返回高德原始 ``pois`` 列表；FIXTURE 模式返回合成记录列表。
        """
        if not self.available():
            return self._fixture_rows()

        longitude = float(kwargs.get("longitude", DEFAULT_LONGITUDE))
        latitude = float(kwargs.get("latitude", DEFAULT_LATITUDE))
        radius_m = int(kwargs.get("radius_m", 1000))
        category = kwargs.get("category") or ""
        page = int(kwargs.get("page", 1))

        params = {
            "key": self._secret(self.env_var),
            "location": f"{longitude},{latitude}",
            "radius": min(radius_m, MAX_RADIUS_M),
            "offset": 25,
            "page": page,
            "extensions": "all",
            "output": "json",
        }
        if category:
            params["types"] = category
        payload = self._http_get(params)
        if str(payload.get("status")) != "1":
            raise SourceUnavailableError(f"高德 POI 接口返回异常: {payload.get('infocode')}")
        return list(payload.get("pois") or [])

    def normalize(self, raw: Any) -> List[Dict[str, Any]]:
        """标准化高德 POI（含 GCJ-02 -> WGS84 纠偏）。

        Args:
            raw: :meth:`fetch` 的返回值。

        Returns:
            标准化 POI 记录列表。
        """
        if not self.available():
            return self._normalize_fixture(raw)
        return self._normalize_live(raw)

    def schema(self) -> Dict[str, Any]:
        """返回标准化 POI 的 JSON Schema。"""
        return json_schema_from_specs(
            POI_FIELD_SPECS,
            title="AISSPRO POI 标准化记录",
            description="统一业态、WGS84 坐标、含 data_source 真实性标识",
            source="AMAP / BAIDU / FIXTURE",
        )

    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------
    def _fixture_rows(self) -> List[Dict[str, Any]]:
        """读取 fixture 中模拟高德口径的记录。"""
        return [row for row in self.load_fixture() if row.get("origin_hint") == "AMAP"]

    def _normalize_fixture(self, raw: Any) -> List[Dict[str, Any]]:
        """标准化 fixture 记录（列结构与 LIVE 一致）。"""
        records = []
        for row in raw or []:
            record = dict(row)
            record["source"] = "FIXTURE"
            record["data_source"] = "FIXTURE"
            record["category"] = normalize_category(record.get("category", ""))
            records.append(apply_spec(record, POI_FIELD_SPECS))
        return records

    def _normalize_live(self, raw: Any) -> List[Dict[str, Any]]:
        """标准化高德原始 POI。"""
        records: List[Dict[str, Any]] = []
        for item in raw or []:
            location = str(item.get("location") or "")
            if "," not in location:
                continue
            raw_lon, raw_lat = location.split(",", 1)
            lon, lat = gcj02_to_wgs84(float(raw_lon), float(raw_lat))
            biz_ext = item.get("biz_ext") or {}
            rating = item.get("rating") or biz_ext.get("rating")
            record = {
                "poi_key": str(item.get("id") or ""),
                "name": str(item.get("name") or ""),
                "category": normalize_category(str(item.get("type") or "")),
                "sub_category": str(item.get("type") or ""),
                "longitude": lon,
                "latitude": lat,
                "address": str(item.get("address") or ""),
                "source": "AMAP",
                "data_source": "LIVE",
                "origin_hint": "",
                "rating": float(rating) if rating not in (None, "") else None,
                "review_count": item.get("biz_ext", {}).get("review_count"),
                "business_area_sqm": (
                    float(item["business_area"]) if item.get("business_area") else None
                ),
                "tel": item.get("tel") or None,
                "open_hours": (item.get("biz_ext") or {}).get("business_time") or None,
                "snapshot_date": self._settings.fixture_snapshot_date,
            }
            if not record["poi_key"] or not record["name"]:
                continue
            records.append(apply_spec(record, POI_FIELD_SPECS))
        return records

    def _http_get(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """发起高德 HTTP GET 请求。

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
            raise SourceUnavailableError(f"高德 POI 请求失败: {exc}") from exc

    def describe(self) -> Dict[str, Optional[str]]:
        """返回适配器自述信息（供运维看板展示）。"""
        status = self.status()
        return {
            "key": status.key,
            "display_name": status.display_name,
            "env_var": status.env_var,
            "data_source": status.data_source,
            "reason": status.reason,
        }
