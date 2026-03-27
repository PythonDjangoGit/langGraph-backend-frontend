package com.example.langgraph.starter;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * 用于自动创建 {@code LangGraphApiClient} 的 Spring Boot 配置属性类。
 *
 * <p>这些值会从 {@code application.yml} 或 {@code application.properties} 中的
 * {@code langgraph.api.*} 命名空间自动绑定。
 */
@ConfigurationProperties(prefix = "langgraph.api")
public class LangGraphApiProperties {
    private boolean enabled = true;
    private String baseUrl = "http://127.0.0.1:8000";
    private Duration connectTimeout = Duration.ofSeconds(10);
    private Duration requestTimeout = Duration.ofSeconds(30);
    private Duration streamTimeout = Duration.ofMinutes(5);
    private int maxRetries = 2;
    private Duration retryDelay = Duration.ofMillis(500);

    /** 表示 Starter 是否应该自动注册 SDK Bean。 */
    public boolean isEnabled() {
        return enabled;
    }

    /** 开启或关闭 Starter 自动装配。 */
    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }

    /** 返回 Python API 的基础地址。 */
    public String getBaseUrl() {
        return baseUrl;
    }

    /** 设置 Python API 的基础地址。 */
    public void setBaseUrl(String baseUrl) {
        this.baseUrl = baseUrl;
    }

    /** 返回 SDK 使用的底层连接超时时间。 */
    public Duration getConnectTimeout() {
        return connectTimeout;
    }

    /** 设置 SDK 使用的底层连接超时时间。 */
    public void setConnectTimeout(Duration connectTimeout) {
        this.connectTimeout = connectTimeout;
    }

    /** 返回普通 JSON 请求使用的超时时间。 */
    public Duration getRequestTimeout() {
        return requestTimeout;
    }

    /** 设置普通 JSON 请求使用的超时时间。 */
    public void setRequestTimeout(Duration requestTimeout) {
        this.requestTimeout = requestTimeout;
    }

    /** 返回流式请求使用的超时时间。 */
    public Duration getStreamTimeout() {
        return streamTimeout;
    }

    /** 设置流式请求使用的超时时间。 */
    public void setStreamTimeout(Duration streamTimeout) {
        this.streamTimeout = streamTimeout;
    }

    /** 返回可重试请求允许的自动重试次数。 */
    public int getMaxRetries() {
        return maxRetries;
    }

    /** 设置可重试请求允许的自动重试次数。 */
    public void setMaxRetries(int maxRetries) {
        this.maxRetries = maxRetries;
    }

    /** 返回两次重试之间的等待时长。 */
    public Duration getRetryDelay() {
        return retryDelay;
    }

    /** 设置两次重试之间的等待时长。 */
    public void setRetryDelay(Duration retryDelay) {
        this.retryDelay = retryDelay;
    }
}
