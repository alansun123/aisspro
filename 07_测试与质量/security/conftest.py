"""AISSPRO A5 · 安全用例集公共夹具。

**安全边界（强制）**：攻击性验证（SQL 注入、XSS、越权枚举）**只允许在本地隔离环境**内进行。
本文件提供 :func:`require_local_backend` 守卫：后端地址不是回环地址时直接跳过，
确保测试绝不指向任何外部或生产系统。
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import pytest

from qa_env import BACKEND_URL

#: 允许执行攻击性验证的主机名（仅本机）
LOOPBACK_HOSTNAMES = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def _is_loopback(url: str) -> bool:
    """判断 URL 是否指向本机回环地址。

    Args:
        url: 待判断的服务地址。

    Returns:
        指向本机返回 True。
    """
    host = urlparse(url).hostname or ""
    if host in LOOPBACK_HOSTNAMES:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


@pytest.fixture(scope="session")
def backend_is_local() -> bool:
    """后端是否运行在本机回环地址上。"""
    return _is_loopback(BACKEND_URL)


@pytest.fixture()
def require_local_backend(backend_is_local: bool) -> None:
    """要求后端位于本机，否则跳过攻击性验证。

    这是「渗透测试只能在本地隔离环境进行」硬性边界的自动化落地。
    """
    if not backend_is_local:
        pytest.skip(
            f"安全边界：攻击性验证仅允许针对本地隔离环境执行，"
            f"当前后端地址 {BACKEND_URL} 非回环地址，跳过"
        )


@pytest.fixture(scope="session")
def free_port() -> int:
    """获取一个空闲本地端口（用于启动故障注入桩服务）。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]
