package com.example.langgraph.sdk.model;

/**
 * Basic authenticated user DTO returned by the Python API.
 */
public class User {
    private String id;
    private String username;

    /**
     * Creates an empty DTO for deserialization.
     */
    public User() {
    }

    /**
     * Returns the internal user identifier.
     *
     * @return user id
     */
    public String getId() {
        return id;
    }

    /**
     * Sets the internal user identifier.
     *
     * @param id user id
     */
    public void setId(String id) {
        this.id = id;
    }

    /**
     * Returns the username.
     *
     * @return username
     */
    public String getUsername() {
        return username;
    }

    /**
     * Sets the username.
     *
     * @param username username
     */
    public void setUsername(String username) {
        this.username = username;
    }
}
