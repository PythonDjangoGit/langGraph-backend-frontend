package com.example.langgraph.sdk.model;

import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * Metadata summary for one thread in the thread list response.
 */
public class ThreadInfo {
    @JsonProperty("thread_id")
    private String threadId;
    private String title;
    @JsonProperty("title_source")
    private String titleSource;
    @JsonProperty("last_message_preview")
    private String lastMessagePreview;
    @JsonProperty("updated_at")
    private String updatedAt;

    /**
     * Creates an empty DTO for deserialization.
     */
    public ThreadInfo() {
    }

    /**
     * Returns the thread identifier.
     *
     * @return thread id
     */
    public String getThreadId() {
        return threadId;
    }

    /**
     * Sets the thread identifier.
     *
     * @param threadId thread id
     */
    public void setThreadId(String threadId) {
        this.threadId = threadId;
    }

    /**
     * Returns the user-visible thread title.
     *
     * @return thread title
     */
    public String getTitle() {
        return title;
    }

    /**
     * Sets the user-visible thread title.
     *
     * @param title thread title
     */
    public void setTitle(String title) {
        this.title = title;
    }

    /**
     * Returns the title source, such as auto-generated or manual.
     *
     * @return title source
     */
    public String getTitleSource() {
        return titleSource;
    }

    /**
     * Sets the title source.
     *
     * @param titleSource title source
     */
    public void setTitleSource(String titleSource) {
        this.titleSource = titleSource;
    }

    /**
     * Returns the last message preview shown in thread lists.
     *
     * @return preview text
     */
    public String getLastMessagePreview() {
        return lastMessagePreview;
    }

    /**
     * Sets the last message preview shown in thread lists.
     *
     * @param lastMessagePreview preview text
     */
    public void setLastMessagePreview(String lastMessagePreview) {
        this.lastMessagePreview = lastMessagePreview;
    }

    /**
     * Returns the last update timestamp as returned by the server.
     *
     * @return update timestamp string
     */
    public String getUpdatedAt() {
        return updatedAt;
    }

    /**
     * Sets the last update timestamp as returned by the server.
     *
     * @param updatedAt update timestamp string
     */
    public void setUpdatedAt(String updatedAt) {
        this.updatedAt = updatedAt;
    }
}
