package com.example.langgraph.sdk;

/**
 * Thrown when the Python server returns a 5xx response.
 */
public class LangGraphServerException extends LangGraphHttpException {
    /**
     * Creates a server-side HTTP failure exception.
     *
     * @param statusCode HTTP status code
     * @param message readable message
     * @param responseBody raw response body
     */
    public LangGraphServerException(int statusCode, String message, String responseBody) {
        super(statusCode, message, responseBody);
    }
}
