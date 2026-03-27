# LangGraph Web SDK

Java 11 compatible SDK for the Python LangGraph Web API.

## Covered APIs

- Auth: register, login, logout, current user
- Threads: create, list, rename, delete, state
- Streaming chat: `/messages/stream`
- Streaming resume: `/resume/stream`

## Install

```bash
cd java-sdk
mvn install
```

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>langgraph-web-sdk</artifactId>
  <version>0.1.0</version>
</dependency>
```

## Stability Features

- Cookie-based session reuse
- Configurable connect timeout, request timeout, and stream timeout
- Retry for idempotent calls like `health`, `currentUser`, `listThreads`, `getThreadState`
- Typed exception hierarchy:
  - `LangGraphConnectionException`
  - `LangGraphTimeoutException`
  - `LangGraphAuthenticationException`
  - `LangGraphServerException`
  - `LangGraphHttpException`
- Availability probe via `probeAvailability()` and `isServerAvailable()`

## Example

```java
LangGraphApiClient client = LangGraphApiClient.builder()
        .baseUrl("http://127.0.0.1:8000")
        .connectTimeout(Duration.ofSeconds(5))
        .requestTimeout(Duration.ofSeconds(20))
        .streamTimeout(Duration.ofMinutes(3))
        .maxRetries(2)
        .retryDelay(Duration.ofMillis(500))
        .build();

if (!client.isServerAvailable()) {
    throw new IllegalStateException("LangGraph server is unavailable.");
}

client.login("alice", "secret");
String threadId = client.createThread().getThreadId();
```

## Spring Boot Notes

- Prefer one `LangGraphApiClient` per end-user session if you rely on cookie auth.
- For production, wrap client calls with Resilience4j `Retry` and `CircuitBreaker`.
- Avoid automatic retry for streaming chat/resume endpoints unless your business flow is explicitly idempotent.
