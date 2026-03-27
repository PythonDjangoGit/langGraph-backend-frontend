package com.example.langgraph.sdk.model;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

/**
 * Serialized thread state returned by the Python server.
 *
 * <p>This DTO mirrors the server's generic JSON representation closely and therefore uses maps for
 * message and interrupt payloads.
 */
public class ThreadState {
    @JsonProperty("thread_id")
    private String threadId;
    private List<Map<String, Object>> messages;
    @JsonProperty("llm_calls")
    private int llmCalls;
    private List<Map<String, Object>> interrupts;
    private List<String> next;
    @JsonProperty("tool_denied")
    private boolean toolDenied;

    /**
     * Creates an empty DTO for deserialization.
     */
    public ThreadState() {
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
     * Returns serialized message objects currently stored in the thread state.
     *
     * @return message payload list
     */
    public List<Map<String, Object>> getMessages() {
        return messages;
    }

    /**
     * Sets serialized message objects currently stored in the thread state.
     *
     * @param messages message payload list
     */
    public void setMessages(List<Map<String, Object>> messages) {
        this.messages = messages;
    }

    /**
     * Returns how many LLM calls were recorded in this thread state.
     *
     * @return LLM call count
     */
    public int getLlmCalls() {
        return llmCalls;
    }

    /**
     * Sets how many LLM calls were recorded in this thread state.
     *
     * @param llmCalls LLM call count
     */
    public void setLlmCalls(int llmCalls) {
        this.llmCalls = llmCalls;
    }

    /**
     * Returns serialized interrupt payloads waiting in the current state.
     *
     * @return interrupt payload list
     */
    public List<Map<String, Object>> getInterrupts() {
        return interrupts;
    }

    /**
     * Sets serialized interrupt payloads waiting in the current state.
     *
     * @param interrupts interrupt payload list
     */
    public void setInterrupts(List<Map<String, Object>> interrupts) {
        this.interrupts = interrupts;
    }

    /**
     * Returns the names of next LangGraph nodes scheduled to run.
     *
     * @return next-node list
     */
    public List<String> getNext() {
        return next;
    }

    /**
     * Sets the names of next LangGraph nodes scheduled to run.
     *
     * @param next next-node list
     */
    public void setNext(List<String> next) {
        this.next = next;
    }

    /**
     * Returns whether tool execution was denied in the current thread state.
     *
     * @return tool denial flag
     */
    public boolean isToolDenied() {
        return toolDenied;
    }

    /**
     * Sets whether tool execution was denied in the current thread state.
     *
     * @param toolDenied tool denial flag
     */
    public void setToolDenied(boolean toolDenied) {
        this.toolDenied = toolDenied;
    }
}
