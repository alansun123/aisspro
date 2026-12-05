package com.xiangmeng.locationsystem.security;

import com.xiangmeng.locationsystem.config.RateLimitProperties;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * 滑动窗口限流器（评审问题 1 / 14）。
 *
 * <p>按主体（登录用户优先，匿名请求回落到来源 IP）统计最近 1 分钟内的请求次数，
 * 超过阈值即拒绝。本切片使用进程内实现，不引入 Redis 依赖；
 * 多实例部署时的分布式限流留待 V6（Redis 已列入基础设施选型）。
 *
 * @author A2 Backend
 */
@Component
public class RateLimiter {

    /** 限流窗口长度（毫秒）。 */
    private static final long WINDOW_MILLIS = 60_000L;

    /** 每个主体允许的窗口内最大请求数。 */
    private final int limit;

    /** 主体 → 请求时间戳队列。 */
    private final ConcurrentMap<String, Deque<Long>> hits = new ConcurrentHashMap<>();

    /**
     * 构造限流器。
     *
     * @param properties 限流配置
     */
    public RateLimiter(RateLimitProperties properties) {
        this.limit = Math.max(1, properties.getRequestsPerMinute());
    }

    /**
     * 判断本次请求是否放行。
     *
     * @param key 限流主体标识
     * @return true 表示放行，false 表示触发限流
     */
    public boolean tryAcquire(String key) {
        if (key == null) {
            key = "anonymous";
        }
        long now = System.currentTimeMillis();
        Deque<Long> timestamps = hits.computeIfAbsent(key, ignored -> new ArrayDeque<>());
        synchronized (timestamps) {
            evictExpired(timestamps, now);
            if (timestamps.size() >= limit) {
                return false;
            }
            timestamps.addLast(now);
            return true;
        }
    }

    /**
     * 清空指定主体的限流计数（登录成功后可调用，降低误伤）。
     *
     * @param key 限流主体标识
     */
    public void reset(String key) {
        if (key != null) {
            hits.remove(key);
        }
    }

    /**
     * 定时清理长时间未活动的限流条目，避免内存泄漏。
     */
    @Scheduled(fixedDelay = 60_000L)
    public void evictIdleEntries() {
        long now = System.currentTimeMillis();
        hits.entrySet().removeIf(entry -> {
            Deque<Long> timestamps = entry.getValue();
            synchronized (timestamps) {
                evictExpired(timestamps, now);
                return timestamps.isEmpty();
            }
        });
    }

    /**
     * 当前限流阈值。
     *
     * @return 每分钟允许的请求数
     */
    public int getLimit() {
        return limit;
    }

    /**
     * 移除窗口外的请求时间戳。
     *
     * @param timestamps 请求时间戳队列
     * @param now        当前时间戳
     */
    private void evictExpired(Deque<Long> timestamps, long now) {
        Iterator<Long> iterator = timestamps.iterator();
        while (iterator.hasNext()) {
            if (now - iterator.next() >= WINDOW_MILLIS) {
                iterator.remove();
            } else {
                break;
            }
        }
    }
}
