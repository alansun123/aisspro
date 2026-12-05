package com.xiangmeng.locationsystem.common.util;

import java.util.regex.Pattern;

/**
 * 数据脱敏工具（评审问题 13）。
 *
 * <p>后端响应与日志中不得出现完整手机号、座机号等可直接定位到自然人的敏感信息。
 * 脱敏规则：
 * <ul>
 *   <li>手机号 / 座机号：保留前 3 位与后 4 位，中间以 {@code *} 代替；</li>
 *   <li>地址中的长数字串（门牌号、电话等）：整体替换为 {@code ****}；</li>
 *   <li>姓名：保留首字符，其余以 {@code *} 代替。</li>
 * </ul>
 *
 * @author A2 Backend
 */
public final class MaskingUtils {

    /** 连续 7 位及以上的数字串，视为电话 / 门牌等敏感片段。 */
    private static final Pattern LONG_DIGITS = Pattern.compile("\\d{7,}");

    /** 11 位手机号（3 + 4 + 4）。 */
    private static final Pattern MOBILE = Pattern.compile("(?<!\\d)(1[3-9]\\d)(\\d{4})(\\d{4})(?!\\d)");

    /** 工具类禁止实例化。 */
    private MaskingUtils() {
    }

    /**
     * 脱敏手机号：{@code 13812345678} → {@code 138****5678}。
     *
     * @param phone 原始手机号
     * @return 脱敏结果；输入为空时返回 null
     */
    public static String maskPhone(String phone) {
        if (phone == null || phone.isBlank()) {
            return null;
        }
        String trimmed = phone.trim();
        if (trimmed.length() < 7) {
            return "***";
        }
        return MOBILE.matcher(trimmed)
                .replaceAll("$1****$3")
                .replaceAll("(?<!\\d)(\\d{3})\\d+(\\d{4})(?!\\d)", "$1****$2");
    }

    /**
     * 脱敏地址：把其中的长数字串（电话、门牌号等）替换为 {@code ****}。
     *
     * @param address 原始地址
     * @return 脱敏结果；输入为空时返回 null
     */
    public static String maskAddress(String address) {
        if (address == null || address.isBlank()) {
            return null;
        }
        return LONG_DIGITS.matcher(address).replaceAll("****");
    }

    /**
     * 脱敏姓名：保留首字符，其余以 {@code *} 代替。
     *
     * @param name 原始姓名
     * @return 脱敏结果；输入为空时返回 null
     */
    public static String maskName(String name) {
        if (name == null || name.isBlank()) {
            return null;
        }
        String trimmed = name.trim();
        if (trimmed.length() == 1) {
            return trimmed;
        }
        return trimmed.charAt(0) + "*".repeat(trimmed.length() - 1);
    }

    /**
     * 通用文本脱敏：同时处理手机号与长数字串，用于日志中的自由文本。
     *
     * @param text 原始文本
     * @return 脱敏结果；输入为空时返回 null
     */
    public static String maskText(String text) {
        if (text == null || text.isBlank()) {
            return null;
        }
        String masked = MOBILE.matcher(text).replaceAll("$1****$3");
        return LONG_DIGITS.matcher(masked).replaceAll("****");
    }
}
