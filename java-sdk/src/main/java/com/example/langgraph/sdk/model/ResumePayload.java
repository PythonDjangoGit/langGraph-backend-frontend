package com.example.langgraph.sdk.model;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.Map;

/**
 * Resume payload sent back to the server after an interrupt.
 *
 * <p>This object supports both simple approve/reject decisions and approval with edited tool
 * arguments.
 */
public class ResumePayload {
    private String action;
    @JsonProperty("tool_args")
    private Map<String, Object> toolArgs;

    /**
     * Creates an empty payload for deserialization.
     */
    public ResumePayload() {
    }

    /**
     * Creates a populated resume payload.
     *
     * @param action action name such as {@code approve} or {@code reject}
     * @param toolArgs optional edited tool arguments
     */
    public ResumePayload(String action, Map<String, Object> toolArgs) {
        this.action = action;
        this.toolArgs = toolArgs;
    }

    /**
     * Creates an approval payload without edited arguments.
     *
     * @return approval payload
     */
    public static ResumePayload approve() {
        return new ResumePayload("approve", Map.of());
    }

    /**
     * Creates an approval payload with edited tool arguments.
     *
     * @param toolArgs edited arguments to execute
     * @return approval payload
     */
    public static ResumePayload approve(Map<String, Object> toolArgs) {
        return new ResumePayload("approve", toolArgs);
    }

    /**
     * Creates a rejection payload.
     *
     * @return rejection payload
     */
    public static ResumePayload reject() {
        return new ResumePayload("reject", null);
    }

    /**
     * Returns the resume action.
     *
     * @return action value
     */
    public String getAction() {
        return action;
    }

    /**
     * Sets the resume action.
     *
     * @param action action value
     */
    public void setAction(String action) {
        this.action = action;
    }

    /**
     * Returns the edited tool arguments.
     *
     * @return tool argument map, or {@code null}
     */
    public Map<String, Object> getToolArgs() {
        return toolArgs;
    }

    /**
     * Sets the edited tool arguments.
     *
     * @param toolArgs edited argument map
     */
    public void setToolArgs(Map<String, Object> toolArgs) {
        this.toolArgs = toolArgs;
    }
}
