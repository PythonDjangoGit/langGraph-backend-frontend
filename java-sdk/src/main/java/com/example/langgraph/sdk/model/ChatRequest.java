package com.example.langgraph.sdk.model;

/**
 * Request body used when sending a user message to a thread.
 */
public class ChatRequest {
    private String message;

    /**
     * Creates an empty request for deserialization.
     */
    public ChatRequest() {
    }

    /**
     * Creates a chat request with a message body.
     *
     * @param message user message content
     */
    public ChatRequest(String message) {
        this.message = message;
    }

    /**
     * Returns the message content.
     *
     * @return user message
     */
    public String getMessage() {
        return message;
    }

    /**
     * Sets the message content.
     *
     * @param message user message
     */
    public void setMessage(String message) {
        this.message = message;
    }
}
