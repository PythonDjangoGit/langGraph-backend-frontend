package com.example.langgraph.sdk;

/**
 * Thrown when the SDK cannot establish or maintain a connection to the Python server.
 */
public class LangGraphConnectionException extends LangGraphApiException {
    /**
     * Creates a connection failure exception.
     *
     * @param message readable message
     * @param cause underlying transport exception
     */
    public LangGraphConnectionException(String message, Throwable cause) {
        super(message, cause);
    }
}
