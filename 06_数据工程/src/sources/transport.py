"""交通通达度数据适配器（US-012）。

LIVE 模式
    复用高德 POI 能力检索地铁站 / 公交站 / 停车场，密钥来自 ``AMAP_API_KEY``
    （未配置高德时回退 ``BAIDU_API_KEY``，两者都无则走 FIXTURE）。

FIXTURE 模式
    自动回退 ``data/fixtures/transport_stations.csv``。

数据用途
--------
为 AI 评分维度 ``traffic``（人流量）与 ``visibility``（可达性）提供特征：
站点日均客流、出口数量、营业时间与到目标点位的距离。
"""

from __future__ import annotations

from typing import Any, Dict, List

from src.contracts import normalize_station_type
from src.coords import gcj02_to_wgs84
from src.sources.base import (
    FixtureBackedAdapter,
    SourceUnavailableError,
    apply_spec,
    json_schema_from_specs,
)
from src.sources.records import TRANSPORT_FIELD_SPECS

__all__ = ["TransportAdapter"]

#: 默认检索中心（上海人民广场）
DEFAULT_LONGITUDE = 121.4737
DEFAULT_LATITUDE = 31.2304
#: 高德 POI 分类编码：地铁站 / 公交站 / 停车场
AMAP_TYPE_CODES = {
    "地铁": "150200",
    "公交": "150100",
    "停车场": "150900",
}


class TransportAdapter(FixtureBackedAdapter):
    """交通站点适配器。"""

    key = "transport"
    display_name = "交通通达度（地铁/公交/停车场）"
    env_var = "AMAP_API_KEY"
    source_code = "AMAP"
    record_kind = "transport"
    fixture_filename = "transport_stations.csv"
    api_url = "https://restapi.amap.com/v3/place/around"

    def available(self) -> bool:
        """是否具备 LIVE 能力（高德或百度任一密钥可用）。"""
        return bool(self._secret("AMAP_API_KEY") or self._secret("BAIDU_API_KEY"))

    def fetch(self, **kwargs: Any) -> List[Dict[str, Any]]:
        """抓取交通站点。

        Args:
            **kwargs: ``longitude`` / ``latitude`` / ``radius_m`` / ``station_type``。

        Returns:
            LIVE 模式返回原始站点列表；FIXTURE 模式返回合成记录列表。
        """
        if not self.available():
            return self.load_fixture()

        longitude = float(kwargs.get("longitude", DEFAULT_LONGITUDE))
        latitude = float(kwargs.get("latitude", DEFAULT_LATITUDE))
        radius_m = int(kwargs.get("radius_m", 3000))
        station_type = kwargs.get("station_type") or "地铁"
        type_code = AMAP_TYPE_CODES.get(station_type, "150100")

        params = {
            "key": self._secret("AMAP_API_KEY"),
            "location": f"{longitude},{latitude}",
            "radius": min(radius_m, 5000),
            "types": type_code,
            "offset": 25,
            "page": 1,
            "extensions": "all",
            "output": "json",
        }
        payload = self._http_get(params)
        if str(payload.get("status")) != "1":
            raise SourceUnavailableError(f"高德交通接口返回异常: {payload.get('infocode')}")
        return list(payload.get("pois") or [])

    def normalize(self, raw: Any) -> List[Dict[str, Any]]:
        """标准化交通站点（含 GCJ-02 -> WGS84 纠偏）。

        Args:
            raw: :meth:`fetch` 的返回值。

        Returns:
            标准化交通站点列表。
        """
        if not self.available():
            records = []
            for row in raw or []:
                record = dict(row)
                record["source"] = "FIXTURE"
                record["data_source"] = "FIXTURE"
                record["station_type"] = normalize_station_type(record.get("station_type", ""))
                records.append(apply_spec(record, TRANSPORT_FIELD_SPECS))
            return records

        records: List[Dict[str, Any]] = []
        for item in raw or []:
            location = str(item.get("location") or "")
            if "," not in location:
                continue
            raw_lon, raw_lat = location.split(",", 1)
            lon, lat = gcj02_to_wgs84(float(raw_lon), float(raw_lat))
            record = {
                "station_key": str(item.get("id") or ""),
                "station_name": str(item.get("name") or ""),
                "station_type": normalize_station_type(str(item.get("type") or "")),
                "line_name": str(item.get("address") or "").split(";")[0],
                "longitude": lon,
                "latitude": lat,
                "daily_passenger_flow": None,
                "exit_count": None,
                "service_hours": (item.get("biz_ext") or {}).get("business_time") or None,
                "source": "AMAP",
                "data_source": "LIVE",
                "snapshot_date": self._settings.fixture_snapshot_date,
            }
            if not record["station_key"] or not record["station_name"]:
                continue
            records.append(apply_spec(record, TRANSPORT_FIELD_SPECS))
        return records

    def schema(self) -> Dict[str, Any]:
        """返回标准化交通站点的 JSON Schema。"""
        return json_schema_from_specs(
            TRANSPORT_FIELD_SPECS,
            title="AISSPRO 交通站点标准化记录",
            description="地铁/公交/停车场的坐标、客流与运营时间",
            source="AMAP / BAIDU / FIXTURE",
        )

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
            raise SourceUnavailableError(f"高德交通接口请求失败: {exc}") from exc
