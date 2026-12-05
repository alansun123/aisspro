package com.xiangmeng.locationsystem.common.util;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/**
 * {@link MaskingUtils} 单元测试（评审问题 13 数据脱敏）。
 *
 * @author A2 Backend
 */
class MaskingUtilsTest {

    @Test
    @DisplayName("手机号脱敏：保留前 3 位与后 4 位")
    void maskPhone_masksMiddleDigits() {
        assertThat(MaskingUtils.maskPhone("13812345678")).isEqualTo("138****5678");
    }

    @Test
    @DisplayName("手机号脱敏：非 11 位号码同样脱敏")
    void maskPhone_masksNonMobileNumber() {
        assertThat(MaskingUtils.maskPhone("02112345678")).doesNotContain("12345678");
    }

    @Test
    @DisplayName("手机号脱敏：空值返回 null，过短号码返回掩码")
    void maskPhone_handlesEdgeCases() {
        assertThat(MaskingUtils.maskPhone(null)).isNull();
        assertThat(MaskingUtils.maskPhone("   ")).isNull();
        assertThat(MaskingUtils.maskPhone("123")).isEqualTo("***");
    }

    @Test
    @DisplayName("地址脱敏：长数字串被整体替换")
    void maskAddress_replacesLongDigitRuns() {
        String masked = MaskingUtils.maskAddress("上海市浦东新区世纪大道 13812345678 号");

        assertThat(masked).doesNotContain("13812345678");
        assertThat(masked).contains("****");
        assertThat(masked).contains("上海市浦东新区");
    }

    @Test
    @DisplayName("地址脱敏：空值返回 null")
    void maskAddress_handlesNull() {
        assertThat(MaskingUtils.maskAddress(null)).isNull();
        assertThat(MaskingUtils.maskAddress("")).isNull();
    }

    @Test
    @DisplayName("姓名脱敏：保留首字符")
    void maskName_keepsFirstCharacter() {
        assertThat(MaskingUtils.maskName("张三")).isEqualTo("张*");
        assertThat(MaskingUtils.maskName("欧阳修")).isEqualTo("欧**");
        assertThat(MaskingUtils.maskName("李")).isEqualTo("李");
        assertThat(MaskingUtils.maskName(null)).isNull();
    }

    @Test
    @DisplayName("文本脱敏：同时处理手机号与长数字串")
    void maskText_masksSensitivePatterns() {
        String masked = MaskingUtils.maskText("联系 13812345678 或 4001234567 即可");

        assertThat(masked).doesNotContain("13812345678");
        assertThat(masked).doesNotContain("4001234567");
        assertThat(MaskingUtils.maskText(null)).isNull();
    }
}
