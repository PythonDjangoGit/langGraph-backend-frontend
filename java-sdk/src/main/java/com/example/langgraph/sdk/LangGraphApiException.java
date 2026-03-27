package com.example.langgraph.sdk;

/**
 * Base runtime exception for all SDK-level failures.
 *
 * <p>More specific subclasses represent connection, timeout, authentication, and HTTP-layer
 * failures.
 */
public class LangGraphApiException extends RuntimeException {
    /**
     * Creates an exception with a message only.
     *
     * @param message readable diagnostic message
     */
    public LangGraphApiException(String message) {
        super(message);
    }

    /**
     * Creates an exception with both a message and an underlying cause.
     *
     * @param message readable diagnostic message
     * @param cause original failure cause
     */
    public LangGraphApiException(String message, Throwable cause) {
        super(message, cause);
    }
}
