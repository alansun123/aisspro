"""半径查询结果缓存（Redis）。

用途
----
AI 评分与前端地图标注会对同一候选点反复查询周边 POI（500m / 1km / 3km），
本模块把「半径查询结果」缓存到 Redis，并提供按命名空间整体失效的能力。

设计约束
--------
* **可降级**：未配置 Redis、未安装 ``redis`` 客户端或后端故障时，
  :class:`RadiusQueryCache` 自动退化为「直通」（不缓存、不抛错），
  数据层在无 Redis 环境下仍可正常运行；
* **键确定性**：键由「命名空间 + 中心点（6 位小数）+ 半径 + 业态 + 条数上限」拼成，
  同一查询必得同一键，保证命中与可复现；
* **不缓存真实性语义**：缓存值只是查询结果的 JSON 快照，
  ``data_source``（FIXTURE / LIVE）随结果一起缓存，不做改写。

连接信息来源：``REDIS_URL`` > ``REDIS_HOST`` / ``REDIS_PORT`` / ``REDIS_DB`` /
``REDIS_PASSWORD``（与 CI job env 同名）。凭据只走环境变量，不入库。
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

__all__ = ["RadiusQueryCache", "resolve_redis_url"]


def resolve_redis_url() -> str:
    """从环境变量解析 Redis 连接串。

    Returns:
        Redis URL；未配置时返回空串。
    """
    explicit = os.getenv("REDIS_URL", "").strip()
    if explicit:
        return explicit
    host = os.getenv("REDIS_HOST", "").strip()
    if not host:
        return ""
    port = os.getenv("REDIS_PORT", "6379").strip()
    database = os.getenv("REDIS_DB", "0").strip()
    password = os.getenv("REDIS_PASSWORD", "")
    auth = f":{password}@" if password else ""
    return f"redis://{auth}{host}:{port}/{database}"


def _import_redis() -> Optional[Any]:
    """按可用性导入 redis 客户端模块（缺失时返回 ``None``）。"""
    try:
        import redis  # type: ignore

        return redis
    except ImportError:  # pragma: no cover - 依赖缺失路径
        return None


def _as_text(value: Any) -> str:
    """把 ``bytes`` 键/值统一成 ``str``（兼容未开 ``decode_responses`` 的客户端）。"""
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return str(value)


class RadiusQueryCache:
    """半径查询结果缓存。

    Args:
        url: Redis 连接串；为空表示不启用缓存（直通）。
        namespace: 键命名空间，失效时按该前缀整体清理。
        ttl_seconds: 缓存有效期（秒）。
        client: 注入的客户端（测试用）；为 ``None`` 时按 ``url`` 惰性创建。
    """

    def __init__(
        self,
        url: str = "",
        namespace: str = "aisspro:poi-radius",
        ttl_seconds: int = 300,
        client: Optional[Any] = None,
    ) -> None:
        self.url = url
        self.namespace = namespace.rstrip(":")
        self.ttl_seconds = int(ttl_seconds)
        self._client = client
        self._owns_client = client is None

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------
    @classmethod
    def from_env(
        cls,
        namespace: str = "aisspro:poi-radius",
        ttl_seconds: int = 300,
    ) -> "RadiusQueryCache":
        """按环境变量构建缓存实例（未配置 Redis 时为直通）。"""
        return cls(url=resolve_redis_url(), namespace=namespace, ttl_seconds=ttl_seconds)

    @property
    def client(self) -> Optional[Any]:
        """惰性获取 Redis 客户端；不可用时返回 ``None``。"""
        if self._client is None and self.url:
            module = _import_redis()
            if module is None:  # pragma: no cover - 依赖缺失路径
                return None
            self._client = module.Redis.from_url(
                self.url,
                decode_responses=True,
                socket_connect_timeout=3,
                socket_timeout=3,
            )
        return self._client

    @property
    def available(self) -> bool:
        """是否具备可用客户端（未真正连通）。"""
        return self.client is not None

    def ping(self) -> bool:
        """探测后端连通性；不可用或异常一律返回 ``False``。"""
        client = self.client
        if client is None:
            return False
        try:
            return bool(client.ping())
        except Exception:  # noqa: BLE001 - 缓存故障不影响主链路
            return False

    def close(self) -> None:
        """关闭自建客户端连接（注入的客户端不关）。"""
        if self._client is not None and self._owns_client:
            try:
                self._client.close()
            except Exception:  # noqa: BLE001 - 关闭失败无需影响主链路
                pass
            self._client = None

    # ------------------------------------------------------------------
    # 键与读写
    # ------------------------------------------------------------------
    def build_key(
        self,
        longitude: float,
        latitude: float,
        radius_m: float,
        category: Optional[str] = None,
        limit: int = 1000,
    ) -> str:
        """构造确定性缓存键。

        Args:
            longitude: 中心经度（WGS84）。
            latitude: 中心纬度（WGS84）。
            radius_m: 半径（米）。
            category: 业态过滤；``None`` 表示不过滤。
            limit: 条数上限。

        Returns:
            缓存键字符串。
        """
        return ":".join(
            [
                self.namespace,
                f"{float(longitude):.6f}",
                f"{float(latitude):.6f}",
                f"{int(radius_m)}",
                category or "*",
                str(int(limit)),
            ]
        )

    def get(self, key: str) -> Optional[List[Dict[str, Any]]]:
        """读取缓存；未命中、不可用或反序列化失败均返回 ``None``。"""
        client = self.client
        if client is None:
            return None
        try:
            raw = client.get(key)
        except Exception:  # noqa: BLE001 - 缓存故障不影响主链路
            return None
        if raw is None:
            return None
        try:
            value = json.loads(_as_text(raw))
        except (ValueError, TypeError):
            return None
        return value if isinstance(value, list) else None

    def set(
        self,
        key: str,
        value: List[Dict[str, Any]],
        ttl_seconds: Optional[int] = None,
    ) -> bool:
        """写入缓存。

        Args:
            key: 缓存键。
            value: 查询结果列表。
            ttl_seconds: 覆盖默认有效期。

        Returns:
            是否写入成功（不可用或异常返回 ``False``）。
        """
        client = self.client
        if client is None:
            return False
        payload = json.dumps(value, ensure_ascii=False, default=str)
        try:
            client.setex(
                key, int(ttl_seconds if ttl_seconds is not None else self.ttl_seconds), payload
            )
        except Exception:  # noqa: BLE001 - 缓存故障不影响主链路
            return False
        return True

    def get_or_set(
        self,
        key: str,
        compute: Callable[[], List[Dict[str, Any]]],
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """命中则返回缓存，未命中则计算并回填。

        Args:
            key: 缓存键。
            compute: 未命中时的计算函数（真实数据库查询）。

        Returns:
            ``(结果, 是否命中缓存)``。
        """
        cached = self.get(key)
        if cached is not None:
            return cached, True
        value = compute()
        self.set(key, value)
        return value, False

    def invalidate(self) -> int:
        """按命名空间整体失效。

        Returns:
            实际删除的键数量；不可用时返回 0。
        """
        client = self.client
        if client is None:
            return 0
        deleted = 0
        try:
            for key in client.scan_iter(match=f"{self.namespace}:*", count=500):
                deleted += int(client.delete(key))
        except Exception:  # noqa: BLE001 - 缓存故障不影响主链路
            return deleted
        return deleted

    def keys(self) -> List[str]:
        """列出当前命名空间下的键（排查用）。"""
        client = self.client
        if client is None:
            return []
        try:
            return [
                _as_text(key) for key in client.scan_iter(match=f"{self.namespace}:*", count=500)
            ]
        except Exception:  # noqa: BLE001
            return []

    def __iter__(self) -> Iterator[str]:
        return iter(self.keys())
