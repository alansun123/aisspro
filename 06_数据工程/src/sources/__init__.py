"""数据源适配器包。

对外暴露五个可插拔适配器：

==============  ==================  ====================  ================
key             适配器              密钥环境变量          数据内容
==============  ==================  ====================  ================
amap_poi        AmapPoiAdapter      AMAP_API_KEY          POI
baidu_poi       BaiduPoiAdapter     BAIDU_API_KEY         POI
nbs_population  NbsPopulationAdapter NBS_API_KEY          人口密度
transport       TransportAdapter    AMAP_API_KEY          地铁/公交/停车场
competitor      CompetitorAdapter   AMAP/BAIDU_API_KEY    竞品门店
==============  ==================  ====================  ================

密钥缺失时全部自动回退到 ``data/fixtures`` 下的合成数据，**只改 ``.env`` 即可切换真实源**。
"""

from src.sources.base import (
    DATA_SOURCE_FIXTURE,
    DATA_SOURCE_LIVE,
    FixtureBackedAdapter,
    FixtureNotFoundError,
    SourceAdapter,
    SourceError,
    SourceRegistry,
    SourceStatus,
    SourceUnavailableError,
    build_registry,
)

__all__ = [
    "DATA_SOURCE_LIVE",
    "DATA_SOURCE_FIXTURE",
    "SourceAdapter",
    "FixtureBackedAdapter",
    "SourceError",
    "SourceUnavailableError",
    "FixtureNotFoundError",
    "SourceStatus",
    "SourceRegistry",
    "build_registry",
]
