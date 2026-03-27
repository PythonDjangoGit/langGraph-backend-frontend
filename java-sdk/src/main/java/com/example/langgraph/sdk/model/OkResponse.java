package com.example.langgraph.sdk.model;

/**
 * Minimal success response used by endpoints that only return an {@code ok} flag.
 */
public class OkResponse {
    private boolean ok;

    /**
     * Creates an empty response for deserialization.
     */
    public OkResponse() {
    }

    /**
     * Returns whether the operation succeeded.
     *
     * @return success flag
     */
    public boolean isOk() {
        return ok;
    }

    /**
     * Sets whether the operation succeeded.
     *
     * @param ok success flag
     */
    public void setOk(boolean ok) {
        this.ok = ok;
    }
}
