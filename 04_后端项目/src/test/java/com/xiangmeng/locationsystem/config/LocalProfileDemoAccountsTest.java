package com.xiangmeng.locationsystem.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;

/**
 * 本地演示 profile 的账号自检（D-010：不再断言口令字面量）。
 *
 * <p><b>断言依据（变更说明）</b>：本测试从 {@code application-local.yml} 解析演示账号，
 * 并断言三件事：
 * <ol>
 *   <li><b>账号名</b>：恰好存在 {@code admin} 与 {@code viewer} 两个演示账号；</li>
 *   <li><b>角色</b>：{@code admin} → {@code ADMIN}、{@code viewer} → {@code USER}；</li>
 *   <li><b>哈希结构</b>：每个账号的值是**格式合法、可被 {@link BCryptPasswordEncoder}
 *       解析**的 BCrypt 哈希（版本前缀 + cost + 22 位盐 + 31 位校验，共 60 字符）。</li>
 * </ol>
 *
 * <p><b>为什么不再断言口令字面量</b>：原断言是「哈希 == README 文档口令」，需要把演示口令
 * 明文写进源码。仓库已公开，明文口令一律不得入库（D-010 清理），因此该断言在技术上
 * 已不可实现，改为断言「哈希结构有效」。代价：不再校验「哈希与某个已知口令是否对应」；
 * 该对应关系由本地联调时的实际登录（401/200）兜底验证，不再由源码固化。
 *
 * @author A2 Backend
 */
class LocalProfileDemoAccountsTest {

    /** 期望存在的演示账号 → 期望角色。 */
    private static final Map<String, String> EXPECTED_ACCOUNTS = Map.of(
            "admin", "ADMIN",
            "viewer", "USER");

    /** BCrypt 哈希的结构校验正则：版本 $2{a,b,x,y}$ + cost(2 位) + 盐(22) + 校验(31) = 60 字符。 */
    private static final String BCRYPT_HASH_REGEX = "^\\$2[abxy]\\$\\d{2}\\$[./A-Za-z0-9]{53}$";

    @Test
    @DisplayName("本地演示账号：账号名与角色符合配置，BCrypt 哈希结构有效（不校验口令字面量）")
    void localProfile_demoAccounts_haveValidAccountsAndRoles() throws Exception {
        Path yml = Path.of("src/main/resources/application-local.yml");
        assertThat(yml).as("未找到 application-local.yml").exists();
        String content = Files.readString(yml, StandardCharsets.UTF_8);

        Pattern pattern = Pattern.compile(
                "([A-Za-z0-9_]+):(\\$2[abxy]\\$\\d\\d\\$[./A-Za-z0-9]+):(ADMIN|USER)");
        Matcher matcher = pattern.matcher(content);
        Map<String, String[]> accounts = new HashMap<>();
        while (matcher.find()) {
            accounts.put(matcher.group(1), new String[]{matcher.group(2), matcher.group(3)});
        }

        assertThat(accounts).as("未从 application-local.yml 解析出演示账号")
                .containsOnlyKeys("admin", "viewer");

        BCryptPasswordEncoder encoder = new BCryptPasswordEncoder();
        for (Map.Entry<String, String[]> entry : accounts.entrySet()) {
            String username = entry.getKey();
            String hash = entry.getValue()[0];
            String role = entry.getValue()[1];

            assertThat(EXPECTED_ACCOUNTS).as("未登记的演示账号：%s", username).containsKey(username);
            assertThat(role).as("账号 %s 的角色不符", username)
                    .isEqualTo(EXPECTED_ACCOUNTS.get(username));

            assertThat(hash).as("账号 %s 的 BCrypt 哈希格式非法", username)
                    .matches(BCRYPT_HASH_REGEX);
            assertThatCode(() -> encoder.matches("__structural_probe__", hash))
                    .as("账号 %s 的 BCrypt 哈希无法被 BCryptPasswordEncoder 解析", username)
                    .doesNotThrowAnyException();
        }
    }
}
