package com.example.langgraph.sdk.model;

/**
 * Result of a lightweight server availability probe.
 */
public class ServerAvailability {
    private final boolean available;
    private final String reason;

    /**
     * Creates an availability result.
     *
     * @param available whether the server is considered reachable and healthy
     * @param reason readable explanation of the result
     */
    public ServerAvailability(boolean available, String reason) {
        this.available = available;
        this.reason = reason;
    }

    /**
     * Returns whether the server was considered available.
     *
     * @return availability flag
     */
    public boolean isAvailable() {
        return available;
    }

    /**
     * Returns the human-readable reason behind the availability result.
     *
     * @return diagnostic reason
     */
    public String getReason() {
        return reason;
    }
}
