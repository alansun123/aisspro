"""国家统计局人口数据适配器（US-011）。

LIVE 模式
    调用国家统计局「国家数据」easyquery 接口，密钥来自 ``NBS_API_KEY``。
    返回值包含行政区划、人口密度、年龄结构与人均可支配收入等指标。

FIXTURE 模式
    未配置 ``NBS_API_KEY`` 时自动回退 ``data/fixtures/population_density.csv``。

.. warning::
   统计局 easyquery 接口的参数（``dbcode`` / ``rowcode`` / ``dfwds``）需与甲方及
   统计局确认最终口径；本迭代 **未获得 API Key**，LIVE 分支为骨架实现，
   FIXTURE 分支为已验证路径。
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

from src.sources.base import (
    FixtureBackedAdapter,
    SourceUnavailableError,
    apply_spec,
    json_schema_from_specs,
)
from src.sources.records import POPULATION_FIELD_SPECS

__all__ = ["NbsPopulationAdapter"]

#: 国家数据 easyquery 查询地址
API_URL = "https://data.stats.gov.cn/easyquery.htm"
#: 默认指标库（年度分省数据）
DEFAULT_DB_CODE = "hgnd"


class NbsPopulationAdapter(FixtureBackedAdapter):
    """国家统计局人口数据适配器。"""

    key = "nbs_population"
    display_name = "国家统计局人口数据"
    env_var = "NBS_API_KEY"
    source_code = "NBS"
    record_kind = "population"
    fixture_filename = "population_density.csv"
    api_url = API_URL

    def available(self) -> bool:
        """是否配置了统计局密钥。"""
        return bool(self._secret(self.env_var))

    def fetch(self, **kwargs: Any) -> List[Dict[str, Any]]:
        """抓取人口统计数据。

        Args:
            **kwargs: ``db_code`` / ``region_code`` / ``data_year``。

        Returns:
            LIVE 模式返回统计数据节点列表；FIXTURE 模式返回合成记录列表。
        """
        if not self.available():
            return self.load_fixture()

        db_code = kwargs.get("db_code", DEFAULT_DB_CODE)
        region_code = kwargs.get("region_code", "310000")
        data_year = kwargs.get("data_year", self._settings.fixture_snapshot_date[:4])
        params = {
            "m": "QueryData",
            "dbcode": db_code,
            "rowcode": "zb",
            "colcode": "sj",
            "wds": json.dumps([{"wdcode": "reg", "valuecode": region_code}]),
            "dfwds": json.dumps([{"wdcode": "sj", "valuecode": str(data_year)}]),
            "k1": self._secret(self.env_var),
        }
        payload = self._http_get(params)
        return self._extract_nodes(payload)

    def normalize(self, raw: Any) -> List[Dict[str, Any]]:
        """标准化人口统计数据。

        Args:
            raw: :meth:`fetch` 的返回值。

        Returns:
            标准化人口记录列表。
        """
        if not self.available():
            records = []
            for row in raw or []:
                record = dict(row)
                record["source"] = "FIXTURE"
                record["data_source"] = "FIXTURE"
                records.append(apply_spec(record, POPULATION_FIELD_SPECS))
            return records

        records: List[Dict[str, Any]] = []
        for node in raw or []:
            code = node.get("code") or {}
            data = node.get("data") or {}
            record = {
                "district_code": str(code.get("reg") or code.get("zb") or ""),
                "district_name": str(data.get("strdata") or ""),
                "longitude": node.get("longitude"),
                "latitude": node.get("latitude"),
                "population_density": node.get("population_density"),
                "population_total": node.get("population_total"),
                "age_0_14_pct": node.get("age_0_14_pct"),
                "age_15_64_pct": node.get("age_15_64_pct"),
                "age_65_plus_pct": node.get("age_65_plus_pct"),
                "avg_annual_income_yuan": node.get("avg_annual_income_yuan"),
                "consumer_power_index": node.get("consumer_power_index"),
                "data_year": node.get("data_year"),
                "source": "NBS",
                "data_source": "LIVE",
                "snapshot_date": self._settings.fixture_snapshot_date,
            }
            if not record["district_code"]:
                continue
            records.append(apply_spec(record, POPULATION_FIELD_SPECS))
        return records

    def schema(self) -> Dict[str, Any]:
        """返回标准化人口记录的 JSON Schema。"""
        return json_schema_from_specs(
            POPULATION_FIELD_SPECS,
            title="AISSPRO 人口密度标准化记录",
            description="行政区划人口密度、年龄结构、收入与消费力指数",
            source="NBS / FIXTURE",
        )

    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_nodes(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        """从 easyquery 响应中提取数据节点。

        Args:
            payload: 原始响应。

        Returns:
            数据节点列表。

        Raises:
            SourceUnavailableError: 响应结构不符合预期。
        """
        return_data = payload.get("returndata") or {}
        nodes = return_data.get("datanodes")
        if nodes is None:
            raise SourceUnavailableError("统计局接口响应缺少 returndata.datanodes")
        return list(nodes)

    def _http_get(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """发起统计局 HTTP GET 请求。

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
                headers={"User-Agent": "AISSPRO-DataEngineer/0.1"},
            )
            response.raise_for_status()
            return response.json()
        except Exception as exc:  # noqa: BLE001 - 统一转换为数据源异常
            raise SourceUnavailableError(f"统计局请求失败: {exc}") from exc
