package com.example.langgraph.sdk;

/**
 * Thrown when authentication or authorization fails, typically for HTTP 401/403 responses.
 */
public class LangGraphAuthenticationException extends LangGraphHttpException {
    /**
     * Creates an authentication failure exception.
     *
     * @param statusCode HTTP status code
     * @param message readable message
     * @param responseBody raw server response
     */
    public LangGraphAuthenticationException(int statusCode, String message, String responseBody) {
        super(statusCode, message, responseBody);
    }
}
