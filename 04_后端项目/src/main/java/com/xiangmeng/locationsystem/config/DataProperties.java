package com.xiangmeng.locationsystem.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * 数据查询相关配置。
 *
 * @author A2 Backend
 */
@ConfigurationProperties(prefix = "aisspro.data")
public class DataProperties {

    /** 单次 POI 查询最多拉取的记录数（分页在内存中完成）。 */
    private int poiMaxFetch = 2000;

    /** 默认每页条数。 */
    private int defaultPageSize = 20;

    /** 允许的最大每页条数。 */
    private int maxPageSize = 100;

    public int getPoiMaxFetch() {
        return poiMaxFetch;
    }

    public void setPoiMaxFetch(int poiMaxFetch) {
        this.poiMaxFetch = poiMaxFetch;
    }

    public int getDefaultPageSize() {
        return defaultPageSize;
    }

    public void setDefaultPageSize(int defaultPageSize) {
        this.defaultPageSize = defaultPageSize;
    }

    public int getMaxPageSize() {
        return maxPageSize;
    }

    public void setMaxPageSize(int maxPageSize) {
        this.maxPageSize = maxPageSize;
    }
}
