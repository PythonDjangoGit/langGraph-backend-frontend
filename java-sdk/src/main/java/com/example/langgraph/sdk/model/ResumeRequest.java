package com.example.langgraph.sdk.model;

/**
 * Request body for the resume streaming endpoint.
 */
public class ResumeRequest {
    private Object resume;

    /**
     * Creates an empty request for deserialization.
     */
    public ResumeRequest() {
    }

    /**
     * Creates a resume request carrying the actual resume payload.
     *
     * @param resume resume object to send
     */
    public ResumeRequest(Object resume) {
        this.resume = resume;
    }

    /**
     * Returns the resume payload object.
     *
     * @return resume payload
     */
    public Object getResume() {
        return resume;
    }

    /**
     * Sets the resume payload object.
     *
     * @param resume resume payload
     */
    public void setResume(Object resume) {
        this.resume = resume;
    }
}
