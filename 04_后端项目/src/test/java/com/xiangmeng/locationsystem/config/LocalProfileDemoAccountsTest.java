package com.xiangmeng.locationsystem.config;

import static org.assertj.core.api.Assertions.assertThat;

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
 * 本地演示 profile 的账号自检。
 *
 * <p>保证 {@code application-local.yml} 中声明的演示账号**真的能用文档口令登录**：
 * 哈希一旦写错，本地联调与 A5 复现 3002 的脚本会直接 401，且极难一眼定位。
 *
 * @author A2 Backend
 */
class LocalProfileDemoAccountsTest {

    /** 演示账号 → README 文档中给出的口令。 */
    private static final Map<String, String> EXPECTED_PASSWORDS = Map.of(
            "admin", "Aisspro@2026",
            "viewer", "Viewer@2026");

    /** 演示账号 → 期望角色。 */
    private static final Map<String, String> EXPECTED_ROLES = Map.of(
            "admin", "ADMIN",
            "viewer", "USER");

    @Test
    @DisplayName("本地演示账号：BCrypt 哈希与文档口令一致，角色按配置下发")
    void localProfile_demoAccounts_areUsable() throws Exception {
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

        assertThat(accounts).as("未从 application-local.yml 解析出演示账号").containsKeys("admin", "viewer");

        BCryptPasswordEncoder encoder = new BCryptPasswordEncoder();
        for (Map.Entry<String, String[]> entry : accounts.entrySet()) {
            String username = entry.getKey();
            String hash = entry.getValue()[0];
            String role = entry.getValue()[1];
            assertThat(EXPECTED_PASSWORDS).containsKey(username);
            assertThat(encoder.matches(EXPECTED_PASSWORDS.get(username), hash))
                    .as("账号 %s 的 BCrypt 哈希与 README 文档口令不一致", username)
                    .isTrue();
            assertThat(role).as("账号 %s 的角色不符", username)
                    .isEqualTo(EXPECTED_ROLES.get(username));
        }
    }
}
