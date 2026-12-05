"""AISSPRO A5 · 测试数据工厂包。

统一从本包导入，避免用例里出现硬编码测试数据（开发规范 6.3）。

子模块：
* :mod:`factories.evaluate_factory` —— 选址评估请求 / 响应、评分维度、枚举常量；
* :mod:`factories.auth_factory`     —— 登录请求与各类 JWT 令牌（含非法令牌）；
* :mod:`factories.db_factory`       —— 数据库行工厂与写入辅助。
"""

from __future__ import annotations

from factories import auth_factory, db_factory, evaluate_factory

__all__ = ["evaluate_factory", "auth_factory", "db_factory"]
