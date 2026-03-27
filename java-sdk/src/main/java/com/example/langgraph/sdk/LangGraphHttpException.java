package com.example.langgraph.sdk;

/**
 * Represents a non-success HTTP response returned by the server.
 */
public class LangGraphHttpException extends LangGraphApiException {
    private final int statusCode;
    private final String responseBody;

    /**
     * Creates an HTTP failure exception.
     *
     * @param statusCode HTTP status code
     * @param message readable message
     * @param responseBody raw response body returned by the server
     */
    public LangGraphHttpException(int statusCode, String message, String responseBody) {
        super(message);
        this.statusCode = statusCode;
        this.responseBody = responseBody;
    }

    /**
     * Returns the HTTP status code returned by the server.
     *
     * @return status code
     */
    public int getStatusCode() {
        return statusCode;
    }

    /**
     * Returns the raw response body associated with the failed request.
     *
     * @return raw response body text
     */
    public String getResponseBody() {
        return responseBody;
    }
}
