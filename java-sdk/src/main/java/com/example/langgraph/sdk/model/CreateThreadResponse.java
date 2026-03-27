package com.example.langgraph.sdk.model;

import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * Response body returned when a new thread is created.
 */
public class CreateThreadResponse {
    @JsonProperty("thread_id")
    private String threadId;

    /**
     * Creates an empty response for deserialization.
     */
    public CreateThreadResponse() {
    }

    /**
     * Returns the new thread identifier.
     *
     * @return thread id
     */
    public String getThreadId() {
        return threadId;
    }

    /**
     * Sets the new thread identifier.
     *
     * @param threadId thread id
     */
    public void setThreadId(String threadId) {
        this.threadId = threadId;
    }
}
