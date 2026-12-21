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
 *   <li>登录账号：手机号走手机号规则，其余保留首尾各 1 位、中间固定打码
 *       （见 {@link #maskAccount(String)}）。</li>
 * </ul>
 *
 * @author A2 Backend
 */
public final class MaskingUtils {

    /** 连续 7 位及以上的数字串，视为电话 / 门牌等敏感片段。 */
    private static final Pattern LONG_DIGITS = Pattern.compile("\\d{7,}");

    /** 11 位手机号（3 + 4 + 4）。 */
    private static final Pattern MOBILE = Pattern.compile("(?<!\\d)(1[3-9]\\d)(\\d{4})(\\d{4})(?!\\d)");

    /** 11 位、以 1 开头的纯数字串 —— 视为手机号账号。 */
    private static final Pattern MOBILE_ACCOUNT = Pattern.compile("^1\\d{10}$");

    /** 账号脱敏时中间部分使用的固定打码串。 */
    private static final String ACCOUNT_MASK = "***";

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

    /**
     * 脱敏登录账号：手机号可作账号使用，日志中不得原样保留。
     *
     * <p>规则：
     * <ul>
     *   <li>纯手机号（11 位、以 1 开头）→ 与 {@link #maskPhone(String)} 同款规则
     *       （{@code 13812345678} → {@code 138****5678}）；</li>
     *   <li>其余账号 → 保留首尾各 1 位，中间以固定长度（3 个 {@code *}）打码
     *       （{@code admin} → {@code a***n}）；</li>
     *   <li>长度不足 4 位的短串 → 整体打码（{@code ab} → {@code ***}），不保留任何字符；</li>
     *   <li>已含掩码字符（{@code *}）的输入视为**已脱敏**，原样返回，保证幂等
     *       （二次脱敏不会把已脱敏手机号进一步压成 {@code 1***8}）；</li>
     *   <li>{@code null} / 空串 / 纯空白 → 返回 {@code null}，不抛异常。</li>
     * </ul>
     *
     * <p>本方法只用于**日志输出**；审计落库的主体（principal）由审计切面独立取自安全上下文，
     * 不受本方法影响，审计可追溯性保持不变。
     *
     * @param account 原始账号
     * @return 脱敏后的账号；输入为空时返回 null
     */
    public static String maskAccount(String account) {
        if (account == null || account.isBlank()) {
            return null;
        }
        String trimmed = account.trim();
        if (MOBILE_ACCOUNT.matcher(trimmed).matches()) {
            return maskPhone(trimmed);
        }
        if (trimmed.indexOf('*') >= 0) {
            return trimmed;
        }
        if (trimmed.length() < 4) {
            return ACCOUNT_MASK;
        }
        return trimmed.charAt(0) + ACCOUNT_MASK + trimmed.charAt(trimmed.length() - 1);
    }
}
