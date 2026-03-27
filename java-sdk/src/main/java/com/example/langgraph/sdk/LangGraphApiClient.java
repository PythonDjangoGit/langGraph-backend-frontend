package com.example.langgraph.sdk;

import com.example.langgraph.sdk.model.AuthRequest;
import com.example.langgraph.sdk.model.AuthResponse;
import com.example.langgraph.sdk.model.ChatRequest;
import com.example.langgraph.sdk.model.CreateThreadResponse;
import com.example.langgraph.sdk.model.HealthResponse;
import com.example.langgraph.sdk.model.OkResponse;
import com.example.langgraph.sdk.model.ResumePayload;
import com.example.langgraph.sdk.model.ResumeRequest;
import com.example.langgraph.sdk.model.ServerAvailability;
import com.example.langgraph.sdk.model.StreamEvent;
import com.example.langgraph.sdk.model.ThreadListResponse;
import com.example.langgraph.sdk.model.ThreadState;
import com.example.langgraph.sdk.model.ThreadUpdateRequest;
import com.example.langgraph.sdk.model.ThreadUpdateResponse;
import com.example.langgraph.sdk.model.User;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.ConnectException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

/**
 * LangGraph Python Web API 的主要 Java 客户端。
 *
 * <p>这个客户端封装了 Python FastAPI 服务暴露的 HTTP 接口，并提供：
 * 基于 cookie 的会话保持、类型化 DTO 解析、可配置超时、幂等请求重试，以及流式聊天接口的 SSE 解析。
 *
 * <p>同一个客户端实例会持有同一个 cookie 容器，因此这个实例上的登录态会在后续调用中持续复用。
 */
public class LangGraphApiClient {
    private final String baseUrl;
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final Duration requestTimeout;
    private final Duration streamTimeout;
    private final int maxRetries;
    private final Duration retryDelay;

    private LangGraphApiClient(Builder builder) {
        this.baseUrl = trimTrailingSlash(builder.baseUrl);
        CookieManager cookieManager = new CookieManager();
        cookieManager.setCookiePolicy(CookiePolicy.ACCEPT_ALL);

        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(builder.connectTimeout)
                .cookieHandler(cookieManager)
                .build();
        this.requestTimeout = builder.requestTimeout;
        this.streamTimeout = builder.streamTimeout;
        this.maxRetries = builder.maxRetries;
        this.retryDelay = builder.retryDelay;
        this.objectMapper = new ObjectMapper()
                .registerModule(new JavaTimeModule())
                .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);
    }

    /** 创建一个带默认配置的构建器。 */
    public static Builder builder() {
        return new Builder();
    }

    /** 调用服务端健康检查接口；这是幂等请求，允许自动重试。 */
    public HealthResponse health() {
        return sendJson("GET", "/api/health", null, HealthResponse.class, true);
    }

    /** 便捷方法，只返回服务是否可用的布尔结果。 */
    public boolean isServerAvailable() {
        return probeAvailability().isAvailable();
    }

    /** 探测服务可用性，并返回带原因说明的结构化结果。 */
    public ServerAvailability probeAvailability() {
        try {
            HealthResponse response = health();
            return new ServerAvailability(
                    response != null && "ok".equalsIgnoreCase(response.getStatus()),
                    response == null ? "Empty health response." : "Health check passed."
            );
        } catch (LangGraphApiException ex) {
            return new ServerAvailability(false, ex.getMessage());
        }
    }

    /** 注册新用户，并把返回的 session cookie 保存在当前客户端实例中。 */
    public User register(String username, String password) {
        return sendJson("POST", "/api/auth/register", new AuthRequest(username, password), AuthResponse.class, false).getUser();
    }

    /** 使用指定用户名和密码登录，并把 session cookie 保存到当前客户端中。 */
    public User login(String username, String password) {
        return sendJson("POST", "/api/auth/login", new AuthRequest(username, password), AuthResponse.class, false).getUser();
    }

    /** 登出当前客户端持有的会话。 */
    public OkResponse logout() {
        return sendJson("POST", "/api/auth/logout", new Object(), OkResponse.class, false);
    }

    /** 获取当前 cookie 会话对应的登录用户。 */
    public User currentUser() {
        return sendJson("GET", "/api/auth/me", null, AuthResponse.class, true).getUser();
    }

    /** 列出当前登录用户可见的全部线程。 */
    public ThreadListResponse listThreads() {
        return sendJson("GET", "/api/threads", null, ThreadListResponse.class, true);
    }

    /** 为当前用户创建一个新的线程。 */
    public CreateThreadResponse createThread() {
        return sendJson("POST", "/api/threads", null, CreateThreadResponse.class, false);
    }

    /** 重命名现有线程。 */
    public ThreadUpdateResponse renameThread(String threadId, String title) {
        return sendJson("PATCH", "/api/threads/" + threadId, new ThreadUpdateRequest(title), ThreadUpdateResponse.class, false);
    }

    /** 删除当前用户拥有的线程。 */
    public OkResponse deleteThread(String threadId) {
        return sendJson("DELETE", "/api/threads/" + threadId, null, OkResponse.class, false);
    }

    /** 获取某个线程最新持久化的状态。 */
    public ThreadState getThreadState(String threadId) {
        return sendJson("GET", "/api/threads/" + threadId + "/state", null, ThreadState.class, true);
    }

    /** 向线程发送用户消息，并同步消费返回的 SSE 流。 */
    public void streamMessage(String threadId, String message, StreamEventListener listener) {
        stream("/api/threads/" + threadId + "/messages/stream", new ChatRequest(message), listener);
    }

    /** 恢复一个此前被 interrupt 中断的线程执行，并消费返回的 SSE 流。 */
    public void resumeStream(String threadId, ResumePayload resumePayload, StreamEventListener listener) {
        stream("/api/threads/" + threadId + "/resume/stream", new ResumeRequest(resumePayload), listener);
    }

    /** 发送普通 JSON 请求，并在请求可重试时按配置进行自动重试。 */
    private <T> T sendJson(String method, String path, Object body, Class<T> responseType, boolean retryable) {
        int attempts = retryable ? Math.max(1, maxRetries + 1) : 1;
        LangGraphApiException lastException = null;
        for (int attempt = 1; attempt <= attempts; attempt++) {
            HttpRequest request = jsonRequest(method, path, body, requestTimeout);
            try {
                HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
                ensureSuccess(response.statusCode(), response.body());
                return objectMapper.readValue(response.body(), responseType);
            } catch (LangGraphHttpException ex) {
                lastException = ex;
            } catch (HttpTimeoutException ex) {
                lastException = new LangGraphTimeoutException("Request timed out for " + path, ex);
            } catch (ConnectException ex) {
                lastException = new LangGraphConnectionException("Could not connect to " + baseUrl + path, ex);
            } catch (IOException ex) {
                lastException = new LangGraphConnectionException("I/O failure for " + path, ex);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new LangGraphApiException("HTTP request interrupted for " + path, ex);
            }

            if (!shouldRetry(retryable, attempt, attempts, lastException)) {
                throw lastException;
            }
            sleepBeforeRetry();
        }
        throw lastException == null ? new LangGraphApiException("Request failed for " + path) : lastException;
    }

    /** 打开一个流式请求，并持续处理 SSE 内容直到结束或失败。 */
    private void stream(String path, Object body, StreamEventListener listener) {
        Objects.requireNonNull(listener, "listener must not be null");
        HttpRequest request = jsonRequest("POST", path, body, streamTimeout);
        try {
            HttpResponse<InputStream> response = httpClient.send(request, HttpResponse.BodyHandlers.ofInputStream());
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                String errorBody = new String(response.body().readAllBytes(), StandardCharsets.UTF_8);
                throw httpException(response.statusCode(), errorBody);
            }
            consumeSse(response.body(), listener);
        } catch (HttpTimeoutException ex) {
            throw new LangGraphTimeoutException("Streaming request timed out for " + path, ex);
        } catch (ConnectException ex) {
            throw new LangGraphConnectionException("Could not connect to " + baseUrl + path, ex);
        } catch (IOException | InterruptedException ex) {
            if (ex instanceof InterruptedException) {
                Thread.currentThread().interrupt();
                throw new LangGraphApiException("Streaming request interrupted for " + path, ex);
            }
            throw new LangGraphConnectionException("Streaming request failed for " + path, ex);
        }
    }

    /** 读取原始 SSE 响应体，并还原成逻辑上的 {@code data: } 事件。 */
    private void consumeSse(InputStream inputStream, StreamEventListener listener) throws IOException {
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(inputStream, StandardCharsets.UTF_8))) {
            String line;
            StringBuilder dataBuffer = new StringBuilder();
            while ((line = reader.readLine()) != null) {
                if (line.isBlank()) {
                    if (dataBuffer.length() > 0) {
                        handleSseData(dataBuffer.toString(), listener);
                        dataBuffer.setLength(0);
                    }
                    continue;
                }
                if (line.startsWith("data: ")) {
                    dataBuffer.append(line, 6, line.length());
                }
            }
            if (dataBuffer.length() > 0) {
                handleSseData(dataBuffer.toString(), listener);
            }
        }
    }

    /** 把一条 JSON SSE 数据解析成 {@link StreamEvent} 并分发给对应回调。 */
    private void handleSseData(String payload, StreamEventListener listener) throws JsonProcessingException {
        StreamEvent event = objectMapper.readValue(payload, StreamEvent.class);
        listener.onEvent(event);
        if ("token".equals(event.getType())) {
            listener.onToken(event.getContent());
            return;
        }
        if ("interrupt".equals(event.getType())) {
            listener.onInterrupt(event.getData());
            return;
        }
        if ("state".equals(event.getType())) {
            listener.onState(event.getData());
            return;
        }
        if ("error".equals(event.getType())) {
            listener.onError(event.getMessage());
            return;
        }
        if ("done".equals(event.getType())) {
            listener.onDone();
        }
    }

    /** 构造带 JSON 头信息的 HTTP 请求，并在有需要时序列化请求体。 */
    private HttpRequest jsonRequest(String method, String path, Object body, Duration timeout) {
        HttpRequest.Builder builder = HttpRequest.newBuilder()
                .uri(URI.create(baseUrl + path))
                .timeout(timeout)
                .header("Accept", "application/json");

        if (body == null) {
            return builder.method(method, HttpRequest.BodyPublishers.noBody()).build();
        }

        String json;
        try {
            json = objectMapper.writeValueAsString(body);
        } catch (JsonProcessingException ex) {
            throw new LangGraphApiException("Failed to serialize request body.", ex);
        }

        return builder
                .header("Content-Type", "application/json")
                .method(method, HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
                .build();
    }

    /** 校验非流式响应的状态码；失败时抛出类型化 HTTP 异常。 */
    private void ensureSuccess(int statusCode, String responseBody) {
        if (statusCode >= 200 && statusCode < 300) {
            return;
        }
        throw httpException(statusCode, responseBody);
    }

    /** 根据状态码和响应内容，把失败结果转换成更具体的 SDK 异常类型。 */
    private LangGraphHttpException httpException(int statusCode, String responseBody) {
        String detail = extractDetail(responseBody);
        if (statusCode == 401 || statusCode == 403) {
            return new LangGraphAuthenticationException(statusCode, "Authentication failed: " + detail, responseBody);
        }
        if (statusCode >= 500) {
            return new LangGraphServerException(statusCode, "Server error: " + detail, responseBody);
        }
        return new LangGraphHttpException(statusCode, "Request failed: " + detail, responseBody);
    }

    /** 如果响应体是 JSON，则优先提取其中的 {@code detail} 字段，否则原样返回。 */
    private String extractDetail(String responseBody) {
        try {
            return objectMapper.readValue(responseBody, new TypeReference<Map<String, Object>>() {}).getOrDefault("detail", responseBody).toString();
        } catch (Exception ex) {
            return responseBody;
        }
    }

    /** 判断一次失败的请求是否应该继续重试。 */
    private boolean shouldRetry(boolean retryable, int attempt, int attempts, LangGraphApiException exception) {
        if (!retryable || attempt >= attempts || exception == null) {
            return false;
        }
        return exception instanceof LangGraphConnectionException
                || exception instanceof LangGraphTimeoutException
                || exception instanceof LangGraphServerException;
    }

    /** 在下一次重试之前等待指定时间。 */
    private void sleepBeforeRetry() {
        try {
            Thread.sleep(retryDelay.toMillis());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new LangGraphApiException("Retry wait interrupted.", ex);
        }
    }

    /** 去掉 baseUrl 末尾的斜杠，避免拼接路径时出现重复分隔符。 */
    private static String trimTrailingSlash(String value) {
        if (value.endsWith("/")) {
            return value.substring(0, value.length() - 1);
        }
        return value;
    }

    /** 用于构造 {@link LangGraphApiClient} 的 Builder。 */
    public static class Builder {
        private String baseUrl = "http://127.0.0.1:8000";
        private Duration connectTimeout = Duration.ofSeconds(10);
        private Duration requestTimeout = Duration.ofSeconds(30);
        private Duration streamTimeout = Duration.ofMinutes(5);
        private int maxRetries = 2;
        private Duration retryDelay = Duration.ofMillis(500);

        /** 设置 Python 服务端的基础地址。 */
        public Builder baseUrl(String baseUrl) {
            this.baseUrl = baseUrl;
            return this;
        }

        /** 设置底层 TCP 连接超时时间。 */
        public Builder connectTimeout(Duration connectTimeout) {
            this.connectTimeout = connectTimeout;
            return this;
        }

        /** 设置普通非流式 API 的请求超时时间。 */
        public Builder requestTimeout(Duration requestTimeout) {
            this.requestTimeout = requestTimeout;
            return this;
        }

        /** 设置流式接口的超时时间。 */
        public Builder streamTimeout(Duration streamTimeout) {
            this.streamTimeout = streamTimeout;
            return this;
        }

        /** 设置可重试请求的最大重试次数。 */
        public Builder maxRetries(int maxRetries) {
            this.maxRetries = Math.max(0, maxRetries);
            return this;
        }

        /** 设置自动重试之间的等待间隔。 */
        public Builder retryDelay(Duration retryDelay) {
            this.retryDelay = retryDelay;
            return this;
        }

        /** 构造最终的客户端实例。 */
        public LangGraphApiClient build() {
            return new LangGraphApiClient(this);
        }
    }
}
