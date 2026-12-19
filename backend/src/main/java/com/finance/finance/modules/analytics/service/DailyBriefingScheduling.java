package com.finance.finance.modules.analytics.service;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(name = "app.analytics.daily-briefing-enabled", havingValue = "true")
public class DailyBriefingScheduling {
    @Bean(defaultCandidate = false)
    ThreadPoolTaskScheduler briefingGenerationScheduler() {
        var scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("daily-briefing-generation-");
        scheduler.setRemoveOnCancelPolicy(true);
        return scheduler;
    }
}
