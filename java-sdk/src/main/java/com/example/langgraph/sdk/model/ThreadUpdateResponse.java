package com.example.langgraph.sdk.model;

/**
 * Response body returned after a thread is renamed.
 */
public class ThreadUpdateResponse {
    private ThreadInfo thread;

    /**
     * Creates an empty DTO for deserialization.
     */
    public ThreadUpdateResponse() {
    }

    /**
     * Returns the updated thread metadata.
     *
     * @return updated thread
     */
    public ThreadInfo getThread() {
        return thread;
    }

    /**
     * Sets the updated thread metadata.
     *
     * @param thread updated thread
     */
    public void setThread(ThreadInfo thread) {
        this.thread = thread;
    }
}
