# LangGraph Spring Boot Starter

Spring Boot starter for `langgraph-web-sdk`.

## Install

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>langgraph-web-spring-boot-starter</artifactId>
  <version>0.1.0</version>
</dependency>
```

## Configuration

```yaml
langgraph:
  api:
    enabled: true
    base-url: http://127.0.0.1:8000
    connect-timeout: 5s
    request-timeout: 20s
    stream-timeout: 3m
    max-retries: 2
    retry-delay: 500ms
```

## Usage

```java
@Service
public class LangGraphGateway {
    private final LangGraphApiClient client;

    public LangGraphGateway(LangGraphApiClient client) {
        this.client = client;
    }

    public String createThreadAfterLogin(String username, String password) {
        client.login(username, password);
        return client.createThread().getThreadId();
    }
}
```

## Notes

- The starter auto-registers a `LangGraphApiClient` bean.
- The bean is only created when `langgraph.api.enabled=true` or the property is absent.
- Because the SDK uses cookie session auth, think carefully before sharing one singleton client across multiple end users. In many server-side applications, you may still want to build client instances per user session in your own service layer.
