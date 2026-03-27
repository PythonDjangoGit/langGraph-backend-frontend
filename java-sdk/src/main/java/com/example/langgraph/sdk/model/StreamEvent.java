package com.example.langgraph.sdk.model;

import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * Generic event object decoded from SSE responses.
 */
public class StreamEvent {
    private String type;
    private String content;
    private Object data;
    private String message;
    @JsonProperty("thread_id")
    private String threadId;

    /**
     * Creates an empty event for JSON deserialization.
     */
    public StreamEvent() {
    }

    /**
     * Returns the event type, such as {@code token}, {@code interrupt}, {@code state}, or
     * {@code done}.
     *
     * @return event type
     */
    public String getType() {
        return type;
    }

    /**
     * Sets the event type.
     *
     * @param type event type
     */
    public void setType(String type) {
        this.type = type;
    }

    /**
     * Returns the token content for token events.
     *
     * @return token text or {@code null}
     */
    public String getContent() {
        return content;
    }

    /**
     * Sets the token content.
     *
     * @param content token text
     */
    public void setContent(String content) {
        this.content = content;
    }

    /**
     * Returns the generic data payload for structured events.
     *
     * @return structured event payload
     */
    public Object getData() {
        return data;
    }

    /**
     * Sets the generic data payload for structured events.
     *
     * @param data structured event payload
     */
    public void setData(Object data) {
        this.data = data;
    }

    /**
     * Returns the error message for error events.
     *
     * @return error message
     */
    public String getMessage() {
        return message;
    }

    /**
     * Sets the error message for error events.
     *
     * @param message error message
     */
    public void setMessage(String message) {
        this.message = message;
    }

    /**
     * Returns the thread id attached to the event when provided by the server.
     *
     * @return thread id
     */
    public String getThreadId() {
        return threadId;
    }

    /**
     * Sets the thread id attached to the event.
     *
     * @param threadId thread id
     */
    public void setThreadId(String threadId) {
        this.threadId = threadId;
    }
}
