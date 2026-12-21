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

    @Test
    @DisplayName("账号脱敏：null / 空串 / 纯空白安全返回 null，不抛异常")
    void maskAccount_handlesNullAndBlank() {
        assertThat(MaskingUtils.maskAccount(null)).isNull();
        assertThat(MaskingUtils.maskAccount("")).isNull();
        assertThat(MaskingUtils.maskAccount("   ")).isNull();
    }

    @Test
    @DisplayName("账号脱敏：11 位手机号走手机号规则")
    void maskAccount_masksMobileAccount() {
        assertThat(MaskingUtils.maskAccount("13812345678")).isEqualTo("138****5678");
        assertThat(MaskingUtils.maskAccount("13812345678")).doesNotContain("12345678");
    }

    @Test
    @DisplayName("账号脱敏：普通账号保留首尾各 1 位，中间固定打码")
    void maskAccount_masksNormalAccount() {
        assertThat(MaskingUtils.maskAccount("admin")).isEqualTo("a***n");
        assertThat(MaskingUtils.maskAccount("viewer")).isEqualTo("v***r");
        assertThat(MaskingUtils.maskAccount("abcdefgh")).isEqualTo("a***h");
    }

    @Test
    @DisplayName("账号脱敏：不足 4 位的短串整体打码，不保留任何字符")
    void maskAccount_masksShortAccount() {
        assertThat(MaskingUtils.maskAccount("a")).isEqualTo("***");
        assertThat(MaskingUtils.maskAccount("ab")).isEqualTo("***");
        assertThat(MaskingUtils.maskAccount("abc")).isEqualTo("***");
    }

    @Test
    @DisplayName("账号脱敏：已含掩码字符的输入视为已脱敏，原样返回（幂等）")
    void maskAccount_keepsAlreadyMaskedInput() {
        assertThat(MaskingUtils.maskAccount("138****5678")).isEqualTo("138****5678");
        assertThat(MaskingUtils.maskAccount("a***n")).isEqualTo("a***n");
        assertThat(MaskingUtils.maskAccount(MaskingUtils.maskAccount("admin"))).isEqualTo("a***n");
        assertThat(MaskingUtils.maskAccount(MaskingUtils.maskAccount("13812345678"))).isEqualTo("138****5678");
    }
}
