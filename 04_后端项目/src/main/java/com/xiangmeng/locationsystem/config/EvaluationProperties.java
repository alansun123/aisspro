package com.xiangmeng.locationsystem.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * 选址评估编排参数。
 *
 * @author A2 Backend
 */
@ConfigurationProperties(prefix = "aisspro.evaluation")
public class EvaluationProperties {

    /** 候选点位自身周边 POI 计数半径（米），对应 AI 特征 {@code poi_count}。 */
    private int poiCountRadiusM = 300;

    /** 租金 / 人口特征的最远搜索半径（米）。 */
    private int featureRadiusM = 3000;

    /** 半径内无任何租金样本时的兜底单价（元/平方米/月），必须大于 0。 */
    private double defaultRentPerSqm = 800D;

    public int getPoiCountRadiusM() {
        return poiCountRadiusM;
    }

    public void setPoiCountRadiusM(int poiCountRadiusM) {
        this.poiCountRadiusM = poiCountRadiusM;
    }

    public int getFeatureRadiusM() {
        return featureRadiusM;
    }

    public void setFeatureRadiusM(int featureRadiusM) {
        this.featureRadiusM = featureRadiusM;
    }

    public double getDefaultRentPerSqm() {
        return defaultRentPerSqm;
    }

    public void setDefaultRentPerSqm(double defaultRentPerSqm) {
        this.defaultRentPerSqm = defaultRentPerSqm;
    }
}
