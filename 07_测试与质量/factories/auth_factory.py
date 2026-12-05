"""AISSPRO A5 · 鉴权与账号工厂。

覆盖开发规范 7.2「所有接口必须鉴权（JWT）」与 7.3「用户密码 BCrypt 加密」，
并为安全用例提供各类非法令牌（过期、篡改、伪造签名、alg=none、格式非法）。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional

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


#: 安全用例要覆盖的非法令牌集合
INVALID_TOKENS = {
    "missing": None,
    "malformed": malformed_token(),
    "expired": expired_token(),
    "wrong_signature": wrong_signature_token(),
    "none_alg": none_alg_token(),
    "tampered": tampered_token(),
}
