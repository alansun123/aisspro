"""AISSPRO 数据工程层（A4 DataEngineer）。

本包提供可插拔的多源数据接入层（:mod:`src.sources`）、坐标纠偏（:mod:`src.coords`）、
数据质量规则（:mod:`src.quality`）与 PostGIS 入库（:mod:`src.storage`）。

所有产出数据均为 **SYNTHETIC DATA（合成数据）**，除非对应数据源在 ``.env`` 中配置了
可用密钥并实际触发了 LIVE 模式。合成数据一律通过 ``data_source=FIXTURE`` 标识。
"""

__all__ = ["__version__"]

__version__ = "0.1.0"
