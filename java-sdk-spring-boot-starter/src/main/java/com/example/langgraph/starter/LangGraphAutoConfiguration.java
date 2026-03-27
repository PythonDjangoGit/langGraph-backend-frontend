package com.example.langgraph.starter;

import com.example.langgraph.sdk.LangGraphApiClient;
import org.springframework.boot.autoconfigure.condition.ConditionalOnClass;
import org.springframework.boot.autoconfigure.condition.ConditionalOnMissingBean;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Spring Boot 自动装配类，用于把 {@link LangGraphApiClient} 暴露为 Bean。
 *
 * <p>只有在以下条件都满足时，才会自动创建这个 Bean：
 * SDK 在 classpath 中、自动装配开关为开启状态、并且用户没有手动声明同类型 Bean。
 */
@Configuration(proxyBeanMethods = false)
@ConditionalOnClass(LangGraphApiClient.class)
@EnableConfigurationProperties(LangGraphApiProperties.class)
@ConditionalOnProperty(prefix = "langgraph.api", name = "enabled", havingValue = "true", matchIfMissing = true)
public class LangGraphAutoConfiguration {

    /** 根据已绑定的 Spring 配置属性构造默认的 {@link LangGraphApiClient} Bean。 */
    @Bean
    @ConditionalOnMissingBean
    public LangGraphApiClient langGraphApiClient(LangGraphApiProperties properties) {
        return LangGraphApiClient.builder()
                .baseUrl(properties.getBaseUrl())
                .connectTimeout(properties.getConnectTimeout())
                .requestTimeout(properties.getRequestTimeout())
                .streamTimeout(properties.getStreamTimeout())
                .maxRetries(properties.getMaxRetries())
                .retryDelay(properties.getRetryDelay())
                .build();
    }
}
