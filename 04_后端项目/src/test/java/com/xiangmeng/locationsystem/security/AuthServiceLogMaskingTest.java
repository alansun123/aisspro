package com.xiangmeng.locationsystem.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import com.xiangmeng.locationsystem.common.exception.BusinessException;
import com.xiangmeng.locationsystem.config.AuthProperties;
import com.xiangmeng.locationsystem.config.JwtProperties;
import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

/**
 * 登录日志账号脱敏测试（①类：审计 / 隐私）。
 *
 * <p>手机号可作账号使用，登录日志若原样打印账号，会把用户手机号原样留在日志里。
 * 本测试用 logback 的 {@link ListAppender} 捕获 {@link AuthService} 的真实日志输出，
 * 断言其中**不含原样账号**。
 *
 * <p>注意：本测试只针对**日志**；审计落库的 principal 由审计切面独立取自安全上下文，
 * 不受日志脱敏影响（审计可追溯性保持不变）。
 *
 * @author A2 Backend
 */
class AuthServiceLogMaskingTest {

    /** 固定测试口令（**测试专用常量，非任何演示账号口令**，仅用于本单元测试）。 */
    private static final String RAW_PASSWORD = "TestOnly-Pwd-2026!";

    /** 固定测试口令的 BCrypt 哈希（运行时生成，保证与 {@link #RAW_PASSWORD} 始终一致）。 */
    private static final String PASSWORD_HASH = new BCryptPasswordEncoder().encode(RAW_PASSWORD);

    /** 用作账号的手机号（11 位，测试数据）。 */
    private static final String MOBILE_ACCOUNT = "13812345678";

    /** 不存在于账号表中的手机号（触发登录失败日志）。 */
    private static final String UNKNOWN_MOBILE_ACCOUNT = "13900000000";

    /** 普通账号（测试数据）。 */
    private static final String NORMAL_ACCOUNT = "admin";

    /** AuthService 的 logback 日志器。 */
    private Logger authLogger;

    /** 日志捕获器。 */
    private ListAppender<ILoggingEvent> appender;

    /** 被测服务。 */
    private AuthService authService;

    @BeforeEach
    void setUp() {
        authLogger = (Logger) LoggerFactory.getLogger(AuthService.class);
        authLogger.setLevel(Level.DEBUG);
        appender = new ListAppender<>();
        appender.start();
        authLogger.addAppender(appender);

        AuthProperties authProperties = new AuthProperties();
        authProperties.setUsers(MOBILE_ACCOUNT + ":" + PASSWORD_HASH + ":ADMIN,"
                + NORMAL_ACCOUNT + ":" + PASSWORD_HASH + ":USER");
        authService = new AuthService(authProperties, encoder(), new JwtService(jwtProperties()));
    }

    @AfterEach
    void tearDown() {
        authLogger.detachAppender(appender);
        appender.stop();
    }

    @Test
    @DisplayName("登录日志：成功与失败两条日志都不含原样账号（手机号 / 普通账号）")
    void loginLogs_doNotContainRawAccount() {
        // 成功登录（手机号账号）
        authService.login(MOBILE_ACCOUNT, RAW_PASSWORD);
        // 成功登录（普通账号）
        authService.login(NORMAL_ACCOUNT, RAW_PASSWORD);
        // 失败登录：账号不存在
        assertThatThrownBy(() -> authService.login(UNKNOWN_MOBILE_ACCOUNT, RAW_PASSWORD))
                .isInstanceOf(BusinessException.class);
        // 失败登录：口令错误
        assertThatThrownBy(() -> authService.login(MOBILE_ACCOUNT, "wrong-password"))
                .isInstanceOf(BusinessException.class);

        List<String> messages = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .toList();

        // 确实抓到了登录日志（否则断言会恒真）
        assertThat(messages).hasSize(4);
        assertThat(messages).allSatisfy(message -> assertThat(message)
                .doesNotContain(MOBILE_ACCOUNT)
                .doesNotContain(UNKNOWN_MOBILE_ACCOUNT)
                .doesNotContain(NORMAL_ACCOUNT));

        // 账号确实被脱敏（而非被整体丢弃）
        assertThat(messages).anyMatch(message -> message.contains("138****5678"));
        assertThat(messages).anyMatch(message -> message.contains("a***n"));
    }

    @Test
    @DisplayName("登录日志：roles 等其他字段保持原样，不受脱敏影响")
    void loginLogs_keepOtherFields() {
        authService.login(MOBILE_ACCOUNT, RAW_PASSWORD);

        List<String> messages = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .toList();

        assertThat(messages).anyMatch(message -> message.contains("roles=[ADMIN]"));
        assertThat(messages).noneMatch(message -> message.contains("password"));
    }

    /**
     * 构造 JWT 配置。
     *
     * @return JWT 配置
     */
    private JwtProperties jwtProperties() {
        JwtProperties jwtProperties = new JwtProperties();
        jwtProperties.setSecret("unit-test-only-jwt-secret-key-0123456789-abcdef");
        jwtProperties.setExpireMinutes(60);
        return jwtProperties;
    }

    /**
     * 构造口令编码器。
     *
     * @return BCrypt 口令编码器
     */
    private PasswordEncoder encoder() {
        return new BCryptPasswordEncoder();
    }
}
