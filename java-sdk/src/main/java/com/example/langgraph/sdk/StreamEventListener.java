package com.example.langgraph.sdk;

import com.example.langgraph.sdk.model.StreamEvent;

/**
 * 用于消费流式聊天接口返回的 SSE 事件回调接口。
 *
 * <p>所有方法都提供默认空实现，因此调用方只需要重写自己关心的回调即可。
 */
public interface StreamEventListener {
    /** 在类型化回调触发前，先收到每一条已解码的通用事件对象。 */
    default void onEvent(StreamEvent event) {
    }

    /** 接收助手增量输出中的 token 或文本片段。 */
    default void onToken(String token) {
    }

    /** 当需要工具审批或其它人工交互时，接收 interrupt payload。 */
    default void onInterrupt(Object interruptData) {
    }

    /** 在一次流式执行结束后，接收最终的线程状态数据。 */
    default void onState(Object stateData) {
    }

    /** 当服务端发出终结性的 {@code done} 事件时触发。 */
    default void onDone() {
    }

    /** 当 SSE 流内包含错误事件时触发。 */
    default void onError(String message) {
    }
}
