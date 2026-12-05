package com.xiangmeng.locationsystem;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * AISSPRO「AI智能选址系统」后端服务入口。
 *
 * <p>包名 {@code com.xiangmeng.locationsystem}，与开发规范 2.1.2 节一致。
 *
 * @author A2 Backend
 */
@SpringBootApplication
@ConfigurationPropertiesScan
@EnableScheduling
public class LocationsystemApplication {

    /**
     * 启动后端服务。
     *
     * @param args 启动参数
     */
    public static void main(String[] args) {
        SpringApplication.run(LocationsystemApplication.class, args);
    }
}
