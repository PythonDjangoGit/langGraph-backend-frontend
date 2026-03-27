package com.example.langgraph.sdk.model;

/**
 * Request body used when renaming a thread.
 */
public class ThreadUpdateRequest {
    private String title;

    /**
     * Creates an empty DTO for deserialization.
     */
    public ThreadUpdateRequest() {
    }

    /**
     * Creates a populated rename request.
     *
     * @param title new thread title
     */
    public ThreadUpdateRequest(String title) {
        this.title = title;
    }

    /**
     * Returns the new thread title.
     *
     * @return thread title
     */
    public String getTitle() {
        return title;
    }

    /**
     * Sets the new thread title.
     *
     * @param title thread title
     */
    public void setTitle(String title) {
        this.title = title;
    }
}
