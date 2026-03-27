package com.example.langgraph.sdk.model;

/**
 * Response returned by the health endpoint.
 */
public class HealthResponse {
    private String status;

    /**
     * Creates an empty response for deserialization.
     */
    public HealthResponse() {
    }

    /**
     * Returns the health status text.
     *
     * @return status such as {@code ok}
     */
    public String getStatus() {
        return status;
    }

    /**
     * Sets the health status text.
     *
     * @param status health status
     */
    public void setStatus(String status) {
        this.status = status;
    }
}
