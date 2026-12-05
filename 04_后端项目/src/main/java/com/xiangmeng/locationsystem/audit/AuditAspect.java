package com.xiangmeng.locationsystem.audit;

import com.xiangmeng.locationsystem.common.util.MaskingUtils;
import jakarta.servlet.http.HttpServletRequest;
import java.util.Arrays;
import java.util.stream.Collectors;
import org.aspectj.lang.ProceedingJoinPoint;
import org.aspectj.lang.annotation.Around;
import org.aspectj.lang.annotation.Aspect;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

/**
 * 敏感操作审计切面（评审问题 15）。
 *
 * <p>审计日志以单行结构化形式输出到 {@code AUDIT} 日志器，便于后续接入集中式日志平台。
 * 审计内容包含：动作、执行人、来源 IP、目标 URI、耗时、结果与异常码；
 * **不记录** 口令、令牌等凭据，请求参数一律经脱敏处理。
 *
 * @author A2 Backend
 */
@Aspect
@Component
public class AuditAspect {

    /** 审计专用日志器，便于独立采集。 */
    private static final Logger auditLog = LoggerFactory.getLogger("AUDIT");

    private static final Logger log = LoggerFactory.getLogger(AuditAspect.class);

    /**
     * 环绕被 {@link Audited} 标注的方法记录审计日志。
     *
     * @param joinPoint 连接点
     * @return 目标方法返回值
     * @throws Throwable 目标方法抛出的异常
     */
    @Around("@annotation(audited)")
    public Object audit(ProceedingJoinPoint joinPoint, Audited audited) throws Throwable {
        long startedAt = System.currentTimeMillis();
        String principal = resolvePrincipal();
        String uri = resolveUri();
        String parameters = describeParameters(joinPoint);
        try {
            Object result = joinPoint.proceed();
            auditLog.info("AUDIT action={} sensitive={} user={} uri={} params={} durationMs={} result=SUCCESS",
                    audited.value(), audited.sensitive(), principal, uri, parameters,
                    System.currentTimeMillis() - startedAt);
            return result;
        } catch (Throwable throwable) {
            auditLog.warn("AUDIT action={} sensitive={} user={} uri={} params={} durationMs={} result=FAILURE error={}",
                    audited.value(), audited.sensitive(), principal, uri, parameters,
                    System.currentTimeMillis() - startedAt, throwable.getClass().getSimpleName());
            throw throwable;
        }
    }

    /**
     * 解析当前执行人。
     *
     * @return 用户名；未认证时返回 {@code anonymous}
     */
    private String resolvePrincipal() {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null || !authentication.isAuthenticated()) {
            return "anonymous";
        }
        String name = authentication.getName();
        return name == null || name.isBlank() ? "anonymous" : name;
    }

    /**
     * 解析当前请求 URI。
     *
     * @return 请求 URI；无请求上下文时返回空串
     */
    private String resolveUri() {
        HttpServletRequest request = currentRequest();
        return request == null ? "" : request.getMethod() + " " + request.getRequestURI();
    }

    /**
     * 获取当前请求。
     *
     * @return 当前请求；不在 Web 上下文中返回 null
     */
    private HttpServletRequest currentRequest() {
        var attributes = RequestContextHolder.getRequestAttributes();
        if (attributes instanceof ServletRequestAttributes servletAttributes) {
            return servletAttributes.getRequest();
        }
        return null;
    }

    /**
     * 描述方法参数（脱敏）。
     *
     * @param joinPoint 连接点
     * @return 参数描述字符串
     */
    private String describeParameters(ProceedingJoinPoint joinPoint) {
        try {
            String joined = Arrays.stream(joinPoint.getArgs())
                    .filter(java.util.Objects::nonNull)
                    .map(arg -> MaskingUtils.maskText(String.valueOf(arg)))
                    .collect(Collectors.joining(", "));
            return joined.length() > 512 ? joined.substring(0, 512) + "..." : joined;
        } catch (RuntimeException ex) {
            log.debug("审计参数序列化失败: {}", ex.getMessage());
            return "<unavailable>";
        }
    }
}
