package com.example.langgraph.sdk;

/**
 * Thrown when a request exceeds the configured timeout.
 */
public class LangGraphTimeoutException extends LangGraphApiException {
    /**
     * Creates a timeout failure exception.
     *
     * @param message readable message
     * @param cause underlying timeout cause
     */
    public LangGraphTimeoutException(String message, Throwable cause) {
        super(message, cause);
    }
}
