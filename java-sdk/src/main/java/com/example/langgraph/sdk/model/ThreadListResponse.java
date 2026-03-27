package com.example.langgraph.sdk.model;

import java.util.List;

/**
 * Response body containing the current user's thread list.
 */
public class ThreadListResponse {
    private List<ThreadInfo> threads;

    /**
     * Creates an empty DTO for deserialization.
     */
    public ThreadListResponse() {
    }

    /**
     * Returns all threads returned by the server.
     *
     * @return thread list
     */
    public List<ThreadInfo> getThreads() {
        return threads;
    }

    /**
     * Sets all threads returned by the server.
     *
     * @param threads thread list
     */
    public void setThreads(List<ThreadInfo> threads) {
        this.threads = threads;
    }
}
