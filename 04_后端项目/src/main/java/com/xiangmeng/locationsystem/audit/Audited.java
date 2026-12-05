package com.xiangmeng.locationsystem.audit;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * 敏感操作审计注解（评审问题 15）。
 *
 * <p>标注在 Controller 方法上，由 {@link AuditAspect} 织入审计日志：
 * 记录操作人、动作、目标 URI、耗时与结果；参数默认脱敏后记录。
 *
 * @author A2 Backend
 */
@Documented
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface Audited {

    /**
     * 审计动作名，例如 {@code LOCATION_EVALUATE}。
     *
     * @return 动作名
     */
    String value();

    /**
     * 是否为敏感操作；敏感操作在审计日志中额外标记。
     *
     * @return 是否敏感
     */
    boolean sensitive() default true;
}
