"""AISSPRO A5 · 鉴权与账号工厂。

覆盖开发规范 7.2「所有接口必须鉴权（JWT）」与 7.3「用户密码 BCrypt 加密」，
并为安全用例提供各类非法令牌（过期、篡改、伪造签名、alg=none、格式非法）。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import socket
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

#: 本地测试密钥（≥32 字节，HS256 要求）；生产密钥由环境变量注入，测试不接触生产凭据
LOCAL_TEST_SECRET = "aisspro-qa-local-only-test-secret-key-0123456789"


def _b64url(data: bytes) -> str:
    """Base64URL 编码（无 padding）。"""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def login_payload(username: str = "qa_tester", password: str = "Qa@Test2026") -> Dict[str, str]:
    """登录请求体。"""
    return {"username": username, "password": password}


def make_jwt(
    payload: Optional[Dict[str, Any]] = None,
    secret: str = LOCAL_TEST_SECRET,
    issuer: str = "aisspro-backend",
    algorithm: str = "HS256",
) -> str:
    """用标准库签发 HS256 JWT。

    不引入额外依赖，便于在无后端环境下构造合法 / 非法令牌做安全断言。

    Args:
        payload: 载荷；``None`` 时使用默认载荷。
        secret: 签名密钥。
        issuer: 签发者。
        algorithm: 算法头；传 ``"none"`` 可构造 alg=none 攻击令牌。

    Returns:
        紧凑格式 JWT。
    """
    body = dict(payload or {})
    body.setdefault("sub", "qa_tester")
    body.setdefault("iss", issuer)
    body.setdefault("iat", int(time.time()))
    body.setdefault("exp", int(time.time()) + 7200)
    body.setdefault("roles", ["USER"])

    header = {"alg": algorithm, "typ": "JWT"}
    if algorithm.lower() == "none":
        signing_input = f"{_b64url(json.dumps(header, separators=(',', ':')).encode())}." \
                        f"{_b64url(json.dumps(body, separators=(',', ':')).encode())}"
        return f"{signing_input}."

    signing_input = f"{_b64url(json.dumps(header, separators=(',', ':')).encode())}." \
                    f"{_b64url(json.dumps(body, separators=(',', ':')).encode())}"
    signature = hmac.new(
        secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{signing_input}.{_b64url(signature)}"


def valid_token(
    username: str = "qa_tester",
    secret: str = LOCAL_TEST_SECRET,
    expires_in: int = 3600,
    roles: Optional[list] = None,
) -> str:
    """构造一个结构合法的令牌。"""
    return make_jwt(
        payload={
            "sub": username,
            "iss": "aisspro-backend",
            "iat": int(time.time()),
            "exp": int(time.time()) + expires_in,
            "roles": roles if roles is not None else ["USER"],
        },
        secret=secret,
    )


def expired_token(secret: str = LOCAL_TEST_SECRET) -> str:
    """已过期的令牌。"""
    return make_jwt(
        payload={
            "sub": "qa_tester",
            "iss": "aisspro-backend",
            "iat": int(time.time()) - 7200,
            "exp": int(time.time()) - 3600,
            "roles": ["USER"],
        },
        secret=secret,
    )


def wrong_signature_token(secret: str = "aisspro-qa-wrong-signature-secret-key-9999999999") -> str:
    """签名不匹配的令牌（密钥错误）。"""
    return valid_token(secret=secret)


def none_alg_token() -> str:
    """``alg=none`` 令牌（算法混淆攻击样本）。"""
    return make_jwt(algorithm="none")


def malformed_token() -> str:
    """格式非法的令牌（不是合法 JWT 结构）。"""
    return "not-a-jwt-token"


def tampered_token(secret: str = LOCAL_TEST_SECRET) -> str:
    """载荷被篡改但签名沿用原值的令牌。"""
    token = valid_token(secret=secret)
    header, payload, signature = token.split(".")
    tampered_payload = _b64url(
        json.dumps(
            {"sub": "admin", "iss": "aisspro-backend", "exp": int(time.time()) + 3600,
             "roles": ["ADMIN"]},
            separators=(",", ":"),
        ).encode()
    )
    return f"{header}.{tampered_payload}.{signature}"


def bearer(token: str) -> Dict[str, str]:
    """Bearer 鉴权头。"""
    return {"Authorization": f"Bearer {token}"}


def login_with_roles(client, username: str, password: str) -> Dict[str, Any]:
    """登录并取回令牌与角色声明（D-003 裁决方案 B：JWT ``roles`` 声明）。

    后端在登录响应 ``data`` 中同时下发 ``token`` 与 ``roles``（``ADMIN`` / ``USER``），
    角色是 3002 角色鉴权断言的前提。

    Args:
        client: 后端 HTTP 客户端。
        username: 账号。
        password: 口令。

    Returns:
        含 ``ok`` / ``token`` / ``roles`` / ``status_code`` 的字典；
        登录失败时 ``ok`` 为 ``False`` 且 ``token`` 为 ``None``。
    """
    response = client.post("/api/v1/auth/login", json=login_payload(username, password))
    if response.status_code != 200:
        return {"ok": False, "token": None, "roles": [], "status_code": response.status_code}
    try:
        data = response.json().get("data") or {}
    except ValueError:
        return {"ok": False, "token": None, "roles": [], "status_code": response.status_code}
    return {
        "ok": True,
        "token": data.get("token"),
        "roles": list(data.get("roles") or []),
        "status_code": response.status_code,
    }


def _decode_chunked(body: str) -> str:
    """解码 chunked 响应体。

    Args:
        body: 原始响应体。

    Returns:
        解码后的文本。
    """
    decoded: List[str] = []
    remainder = body
    while remainder:
        header, sep, rest = remainder.partition("\r\n")
        if not sep:
            break
        try:
            size = int(header.split(";")[0].strip(), 16)
        except ValueError:
            break
        if size == 0:
            break
        decoded.append(rest[:size])
        remainder = rest[size + 2:]
    return "".join(decoded)


def raw_request_with_authorization_header(
    base_url: str,
    path: str,
    authorization_value: str,
    method: str = "GET",
    json_body: Optional[Any] = None,
    timeout: float = 15.0,
) -> Tuple[int, str]:
    """用**裸 socket** 发送带指定 ``Authorization`` 头值的 HTTP 请求。

    **为什么需要它**：``httpx`` / ``requests`` 会在**客户端侧**拒绝含尾随空白的头值
    （如 ``"Bearer    "``），直接抛 ``LocalProtocolError`` —— 请求根本到不了服务端，
    测不出服务端对畸形鉴权头的真实行为。裸 socket 才能原样发出去。

    Args:
        base_url: 服务根地址。
        path: 请求路径。
        authorization_value: ``Authorization`` 头的**原始**值（可含空格）。
        method: HTTP 方法。
        json_body: 请求体（会被序列化为 JSON）；``None`` 表示无请求体。
        timeout: 超时秒数。

    Returns:
        ``(HTTP 状态码, 响应体文本)``。
    """
    parsed = urlparse(base_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    payload = b"" if json_body is None else json.dumps(json_body).encode("utf-8")
    head = (
        f"{method} {path} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        f"Authorization: {authorization_value}\r\n"
        "Content-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode("utf-8")
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.sendall(head + payload)
        chunks: List[bytes] = []
        while True:
            data = sock.recv(65536)
            if not data:
                break
            chunks.append(data)
    raw = b"".join(chunks).decode("utf-8", errors="ignore")
    response_head, _, response_body = raw.partition("\r\n\r\n")
    parts = response_head.split("\r\n")
    status = 0
    if parts and len(parts[0].split()) > 1:
        try:
            status = int(parts[0].split()[1])
        except ValueError:
            status = 0
    if "transfer-encoding: chunked" in response_head.lower():
        response_body = _decode_chunked(response_body)
    return status, response_body


#: 安全用例要覆盖的非法令牌集合
INVALID_TOKENS = {
    "missing": None,
    "malformed": malformed_token(),
    "expired": expired_token(),
    "wrong_signature": wrong_signature_token(),
    "none_alg": none_alg_token(),
    "tampered": tampered_token(),
}
