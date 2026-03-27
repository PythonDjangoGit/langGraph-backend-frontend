package com.example.langgraph.sdk.model;

/**
 * Response body returned by auth endpoints.
 */
public class AuthResponse {
    private User user;

    /**
     * Creates an empty response object for JSON deserialization.
     */
    public AuthResponse() {
    }

    /**
     * Returns the authenticated user payload.
     *
     * @return user object
     */
    public User getUser() {
        return user;
    }

    /**
     * Sets the authenticated user payload.
     *
     * @param user user object
     */
    public void setUser(User user) {
        this.user = user;
    }
}
