package com.example.langgraph.sdk.model;

/**
 * Request body used for register and login endpoints.
 */
public class AuthRequest {
    private String username;
    private String password;

    /**
     * Creates an empty request for JSON deserialization.
     */
    public AuthRequest() {
    }

    /**
     * Creates a populated auth request.
     *
     * @param username account username
     * @param password plaintext password
     */
    public AuthRequest(String username, String password) {
        this.username = username;
        this.password = password;
    }

    /**
     * Returns the username being submitted.
     *
     * @return username
     */
    public String getUsername() {
        return username;
    }

    /**
     * Sets the username being submitted.
     *
     * @param username username
     */
    public void setUsername(String username) {
        this.username = username;
    }

    /**
     * Returns the plaintext password being submitted.
     *
     * @return password
     */
    public String getPassword() {
        return password;
    }

    /**
     * Sets the plaintext password being submitted.
     *
     * @param password password
     */
    public void setPassword(String password) {
        this.password = password;
    }
}
