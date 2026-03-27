<script setup>
import { computed, nextTick, onMounted, ref, watch } from "vue";

const user = ref(null);
const authMode = ref("login");
const authForm = ref({ username: "", password: "" });
const authError = ref("");
const renamingThreadId = ref(null);
const renameDraft = ref("");
const threadId = ref(null);
const threads = ref([]);
const messages = ref([]);
const messageInput = ref("");
const statusText = ref("Booting...");
const pendingInterrupt = ref(null);
const approvalDraft = ref({});
const isStreaming = ref(false);
const showTools = ref(true);
const rejectionNotice = ref("");
const messagesRef = ref(null);
let messageCounter = 0;

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderInlineMarkdown(text) {
  let html = escapeHtml(text);
  html = html.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (_m, label, href) => {
    return `<a href="${href}" target="_blank" rel="noreferrer">${label}</a>`;
  });
  html = html.replace(/`([^`\n]+)`/g, "<code>$1</code>");
  html = html.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/\*([^*\n]+)\*/g, "<em>$1</em>");
  return html;
}

function renderMarkdown(text) {
  const source = String(text || "").replace(/\r\n/g, "\n");
  const codeBlocks = [];
  const working = source.replace(/```([\w-]+)?\n([\s\S]*?)```/g, (_m, lang, code) => {
    const index = codeBlocks.length;
    const label = lang ? `<div class="code-lang">${escapeHtml(lang)}</div>` : "";
    codeBlocks.push(`<pre>${label}<code>${escapeHtml(code.trimEnd())}</code></pre>`);
    return `@@CODEBLOCK_${index}@@`;
  });

  const lines = working.split("\n");
  const blocks = [];
  let paragraph = [];
  let listItems = [];

  function flushParagraph() {
    if (!paragraph.length) return;
    blocks.push(`<p>${paragraph.map((line) => renderInlineMarkdown(line)).join("<br>")}</p>`);
    paragraph = [];
  }

  function flushList() {
    if (!listItems.length) return;
    blocks.push(`<ul>${listItems.map((item) => `<li>${renderInlineMarkdown(item)}</li>`).join("")}</ul>`);
    listItems = [];
  }

  for (const line of lines) {
    if (/^@@CODEBLOCK_\d+@@$/.test(line.trim())) {
      flushParagraph();
      flushList();
      blocks.push(line.trim());
      continue;
    }

    if (!line.trim()) {
      flushParagraph();
      flushList();
      continue;
    }

    const heading = line.match(/^(#{1,6})\s+(.*)$/);
    if (heading) {
      flushParagraph();
      flushList();
      const level = heading[1].length;
      blocks.push(`<h${level}>${renderInlineMarkdown(heading[2])}</h${level}>`);
      continue;
    }

    const listItem = line.match(/^\s*[-*]\s+(.*)$/);
    if (listItem) {
      flushParagraph();
      listItems.push(listItem[1]);
      continue;
    }

    paragraph.push(line);
  }

  flushParagraph();
  flushList();

  return blocks
    .join("\n")
    .replace(/@@CODEBLOCK_(\d+)@@/g, (_m, index) => codeBlocks[Number(index)] || "");
}

function contentToText(content) {
  if (typeof content === "string") return content;
  if (Array.isArray(content)) {
    return content.map((item) => (item?.type === "text" ? item.text : "")).join("");
  }
  return "";
}

function toolCallsToText(toolCalls) {
  if (!toolCalls?.length) return "(tool call)";
  return toolCalls
    .map(
      (toolCall) =>
        `Tool call: ${toolCall.name}\nArgs: ${JSON.stringify(toolCall.args, null, 2)}`
    )
    .join("\n\n");
}

function prettyJson(value) {
  return JSON.stringify(value, null, 2);
}

function valuesEqual(left, right) {
  return JSON.stringify(left) === JSON.stringify(right);
}

function makeApprovalDraft(interruptValue) {
  if (!interruptValue?.editable_fields?.length) return {};
  return Object.fromEntries(
    interruptValue.editable_fields.map((field) => [field.name, field.value ?? ""])
  );
}

function roleLabel(type) {
  if (type === "human") return "User";
  if (type === "ai") return "Assistant";
  if (type === "tool") return "Tool";
  return type;
}

function rowClass(message) {
  return {
    "row-user": message.type === "human",
    "row-ai": message.type === "ai",
    "row-tool": message.type === "tool",
  };
}

function cardClass(message) {
  return {
    "card-user": message.type === "human",
    "card-ai": message.type === "ai",
    "card-tool": message.type === "tool",
  };
}

function normalizeMessage(raw) {
  const isToolCallEnvelope =
    raw.type === "ai" && raw.tool_calls?.length && !contentToText(raw.content);
  const type = isToolCallEnvelope ? "tool" : raw.type;
  const metadata = raw.raw?.data?.additional_kwargs || {};
  const text =
    contentToText(raw.content) ||
    (type === "tool" ? String(raw.content || "") : "") ||
    toolCallsToText(raw.tool_calls);

  return {
    id: `${type}-${messageCounter++}`,
    type,
    text,
    metadata,
    raw,
  };
}

function scrollToBottom() {
  nextTick(() => {
    if (messagesRef.value) {
      messagesRef.value.scrollTop = messagesRef.value.scrollHeight;
    }
  });
}

function syncState(state) {
  messages.value = (state.messages || []).map((message) => normalizeMessage(message));
  pendingInterrupt.value = state.interrupts?.[0]?.value || null;
  rejectionNotice.value = state.tool_denied
    ? "Tool approval was rejected, so the request stopped before the tool could run."
    : "";
  statusText.value = pendingInterrupt.value
    ? "Waiting for tool approval"
    : rejectionNotice.value
      ? "Approval rejected"
      : "Completed";
  scrollToBottom();
}

watch(
  pendingInterrupt,
  (nextValue) => {
    approvalDraft.value = makeApprovalDraft(nextValue);
    if (nextValue) {
      scrollToBottom();
    }
  },
  { immediate: true }
);

async function apiFetch(url, options = {}) {
  const response = await fetch(url, {
    credentials: "same-origin",
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    let message = `Request failed: ${response.status}`;
    try {
      const payload = await response.json();
      message = payload.detail || message;
    } catch (_error) {
      // ignore parsing failures
    }
    throw new Error(message);
  }

  return response;
}

async function loadCurrentUser() {
  try {
    const response = await apiFetch("/api/auth/me", { method: "GET" });
    const data = await response.json();
    user.value = data.user;
    authError.value = "";
    return data.user;
  } catch (_error) {
    user.value = null;
    return null;
  }
}

async function loadThreads() {
  const response = await apiFetch("/api/threads", { method: "GET" });
  const data = await response.json();
  threads.value = data.threads || [];
}

function persistSelectedThread() {
  if (threadId.value && user.value) {
    window.localStorage.setItem(`langgraph-active-thread:${user.value.username}`, threadId.value);
  }
}

async function createThread() {
  const response = await apiFetch("/api/threads", { method: "POST" });
  const data = await response.json();
  threadId.value = data.thread_id;
  messages.value = [];
  pendingInterrupt.value = null;
  rejectionNotice.value = "";
  statusText.value = "New thread created";
  persistSelectedThread();
  await loadThreads();
}

async function refreshThread() {
  if (!threadId.value) return;
  const response = await apiFetch(`/api/threads/${threadId.value}/state`, { method: "GET" });
  const data = await response.json();
  syncState(data);
  persistSelectedThread();
  await loadThreads();
}

async function selectThread(nextThreadId) {
  threadId.value = nextThreadId;
  renamingThreadId.value = null;
  await refreshThread();
}

function startRename(thread) {
  renamingThreadId.value = thread.thread_id;
  renameDraft.value = thread.title;
}

function cancelRename() {
  renamingThreadId.value = null;
  renameDraft.value = "";
}

async function saveRename(threadIdToUpdate) {
  const title = renameDraft.value.trim();
  if (!title) return;
  await apiFetch(`/api/threads/${threadIdToUpdate}`, {
    method: "PATCH",
    body: JSON.stringify({ title }),
  });
  cancelRename();
  await loadThreads();
}

async function removeThread(threadIdToDelete) {
  const targetThread = threads.value.find((item) => item.thread_id === threadIdToDelete);
  const confirmed = window.confirm(
    `Delete this conversation?\n\n${targetThread?.title || "This action cannot be undone."}`
  );
  if (!confirmed) return;

  await apiFetch(`/api/threads/${threadIdToDelete}`, { method: "DELETE" });
  const scopedKey = user.value ? `langgraph-active-thread:${user.value.username}` : null;
  if (scopedKey && window.localStorage.getItem(scopedKey) === threadIdToDelete) {
    window.localStorage.removeItem(scopedKey);
  }
  if (threadId.value === threadIdToDelete) {
    threadId.value = null;
    messages.value = [];
    pendingInterrupt.value = null;
    rejectionNotice.value = "";
  }
  await loadThreads();
  if (!threadId.value) {
    if (threads.value[0]?.thread_id) {
      await selectThread(threads.value[0].thread_id);
    } else {
      await createThread();
    }
  }
}

function ensureLiveAssistant() {
  const last = messages.value[messages.value.length - 1];
  if (last && last.type === "ai" && last.streaming) return last;

  const next = {
    id: `ai-live-${messageCounter++}`,
    type: "ai",
    text: "",
    raw: null,
    streaming: true,
  };
  messages.value.push(next);
  return next;
}

function handleStreamEvent(event) {
  if (event.type === "token") {
    const live = ensureLiveAssistant();
    live.text += event.content;
    scrollToBottom();
    return;
  }

  if (event.type === "interrupt") {
    pendingInterrupt.value = event.data;
    statusText.value = "Waiting for tool approval";
    isStreaming.value = false;
    return;
  }

  if (event.type === "state") {
    syncState(event.data);
    isStreaming.value = false;
    return;
  }

  if (event.type === "error") {
    statusText.value = `Error: ${event.message}`;
    isStreaming.value = false;
  }
}

async function streamRequest(url, payload) {
  isStreaming.value = true;
  statusText.value = "Working...";

  const response = await fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok || !response.body) {
    isStreaming.value = false;
    throw new Error(`Request failed: ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const rawEvent = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);

      if (rawEvent.startsWith("data: ")) {
        handleStreamEvent(JSON.parse(rawEvent.slice(6)));
      }

      boundary = buffer.indexOf("\n\n");
    }
  }

  isStreaming.value = false;
}

async function sendMessage() {
  const message = messageInput.value.trim();
  if (!message || !threadId.value || isStreaming.value) return;

  messages.value.push({
    id: `human-local-${messageCounter++}`,
    type: "human",
    text: message,
    raw: null,
  });
  messageInput.value = "";
  rejectionNotice.value = "";
  scrollToBottom();

  try {
    await streamRequest(`/api/threads/${threadId.value}/messages/stream`, { message });
    await loadThreads();
  } catch (error) {
    statusText.value = `Send failed: ${error.message}`;
    isStreaming.value = false;
  }
}

async function resumeExecution(approved) {
  if (!pendingInterrupt.value || isStreaming.value) return;
  try {
    const resumePayload = approved
      ? {
          action: "approve",
          tool_args: { ...approvalDraft.value },
        }
      : { action: "reject" };
    await streamRequest(`/api/threads/${threadId.value}/resume/stream`, {
      resume: resumePayload,
    });
    await loadThreads();
  } catch (error) {
    statusText.value = `Resume failed: ${error.message}`;
    isStreaming.value = false;
  }
}

function updateApprovalField(fieldName, value) {
  approvalDraft.value = {
    ...approvalDraft.value,
    [fieldName]: value,
  };
}

const hasEditableApprovalFields = computed(
  () => Boolean(pendingInterrupt.value?.editable_fields?.length)
);

const approvalOriginalArgs = computed(() => pendingInterrupt.value?.tool_args || {});

const approvalEditedArgs = computed(() => {
  if (!pendingInterrupt.value) return {};
  if (!hasEditableApprovalFields.value) return pendingInterrupt.value.tool_args || {};
  return {
    ...(pendingInterrupt.value.tool_args || {}),
    ...approvalDraft.value,
  };
});

const approvalHasChanges = computed(
  () => !valuesEqual(approvalOriginalArgs.value, approvalEditedArgs.value)
);

const approvalChangedFields = computed(() => {
  const original = approvalOriginalArgs.value;
  const edited = approvalEditedArgs.value;
  return Object.keys(edited).filter((key) => !valuesEqual(original[key], edited[key]));
});

function toolChangedFields(message) {
  return message.metadata?.changed_fields || [];
}

function toolOriginalArgs(message) {
  return message.metadata?.original_args || null;
}

function toolExecutedArgs(message) {
  return message.metadata?.executed_args || null;
}

function toolSummary(message) {
  return message.metadata?.summary || "";
}

function toolRawResult(message) {
  return message.metadata?.raw_result ?? message.text;
}

async function submitAuth() {
  authError.value = "";
  const endpoint = authMode.value === "login" ? "/api/auth/login" : "/api/auth/register";
  try {
    const response = await apiFetch(endpoint, {
      method: "POST",
      body: JSON.stringify(authForm.value),
    });
    const data = await response.json();
    user.value = data.user;
    authForm.value = { username: "", password: "" };
    await bootstrapThreads();
  } catch (error) {
    if (authMode.value === "register" && /already taken/i.test(error.message)) {
      authError.value = "That username is already taken. Try another one, or switch to sign in.";
      return;
    }
    authError.value = error.message;
  }
}

async function logout() {
  await apiFetch("/api/auth/logout", { method: "POST", body: JSON.stringify({}) });
  if (user.value) {
    window.localStorage.removeItem(`langgraph-active-thread:${user.value.username}`);
  }
  user.value = null;
  threadId.value = null;
  threads.value = [];
  messages.value = [];
  pendingInterrupt.value = null;
  rejectionNotice.value = "";
  renamingThreadId.value = null;
  renameDraft.value = "";
}

async function bootstrapThreads() {
  await loadThreads();
  const scopedKey = user.value ? `langgraph-active-thread:${user.value.username}` : null;
  const savedThreadId = scopedKey ? window.localStorage.getItem(scopedKey) : null;
  const preferredThreadId =
    (savedThreadId && threads.value.find((item) => item.thread_id === savedThreadId)?.thread_id) ||
    threads.value[0]?.thread_id;

  if (preferredThreadId) {
    await selectThread(preferredThreadId);
  } else {
    await createThread();
  }
}

const visibleMessages = computed(() =>
  messages.value.filter((message) => showTools.value || message.type !== "tool")
);

const composerHint = computed(() => {
  if (pendingInterrupt.value) return "A tool is waiting for approval.";
  if (isStreaming.value) return "Streaming assistant output...";
  return "Markdown rendering and interrupt resume are enabled.";
});

onMounted(async () => {
  try {
    const existingUser = await loadCurrentUser();
    if (existingUser) {
      await bootstrapThreads();
    } else {
      statusText.value = "Please sign in";
    }
  } catch (error) {
    statusText.value = `Init failed: ${error.message}`;
  }
});
</script>

<template>
  <div class="page-shell">
    <aside class="sidebar" v-if="user">
      <div class="brand">
        <p class="eyebrow">LangGraph Demo</p>
        <h1>Interrupt Workbench</h1>
        <p class="subtitle">
          Vue-based UI with streaming chat, human approval, tool visibility toggle, and rejection state.
        </p>
      </div>

      <section class="panel">
        <span class="panel-label">Thread</span>
        <div class="thread-meta">
          <button class="ghost-button" type="button" @click="createThread">
            New Thread
          </button>
        </div>
        <div v-if="threads.length" class="thread-list">
          <div
            v-for="item in threads"
            :key="item.thread_id"
            class="thread-item"
            :class="{ 'thread-item-active': item.thread_id === threadId }"
          >
            <button type="button" class="thread-main" @click="selectThread(item.thread_id)">
              <span v-if="renamingThreadId !== item.thread_id" class="thread-item-title">{{ item.title }}</span>
              <input
                v-else
                v-model="renameDraft"
                class="thread-rename-input"
                type="text"
                @click.stop
                @keydown.enter.prevent="saveRename(item.thread_id)"
                @keydown.esc.prevent="cancelRename"
              />
              <span class="thread-item-preview">{{ item.last_message_preview || "No messages yet" }}</span>
            </button>
            <div class="thread-item-actions">
              <button
                v-if="renamingThreadId !== item.thread_id"
                type="button"
                class="ghost-button thread-action"
                @click.stop="startRename(item)"
              >
                Rename
              </button>
              <button
                v-else
                type="button"
                class="ghost-button thread-action"
                @click.stop="saveRename(item.thread_id)"
              >
                Save
              </button>
              <button
                v-if="renamingThreadId === item.thread_id"
                type="button"
                class="ghost-button thread-action"
                @click.stop="cancelRename"
              >
                Cancel
              </button>
              <button
                v-else
                type="button"
                class="ghost-button thread-action danger-button"
                @click.stop="removeThread(item.thread_id)"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      </section>

      <section class="panel">
        <span class="panel-label">Status</span>
        <p class="status-text">{{ statusText }}</p>
        <div class="toggle-row">
          <button class="ghost-button" type="button" @click="refreshThread">
            Refresh
          </button>
        </div>
      </section>

      <section v-if="rejectionNotice" class="panel panel-warning">
        <span class="panel-label">Approval State</span>
        <div class="notice-title">Approval Rejected</div>
        <p class="notice-text">{{ rejectionNotice }}</p>
      </section>

    </aside>

    <main class="chat-layout" v-if="user">
      <header class="chat-header">
        <div>
          <p class="eyebrow">Web UI</p>
          <h2>Chat and Approval Flow</h2>
        </div>
        <div class="header-actions">
          <p class="header-hint">
            User messages stay on the right, assistant replies on the left, and tool calls can be hidden.
          </p>
          <button class="ghost-button" type="button" @click="logout">
            Logout
          </button>
        </div>
      </header>

      <section class="chat-stage">
        <section ref="messagesRef" class="messages">
          <article
            v-for="message in visibleMessages"
            :key="message.id"
            class="message-row"
            :class="rowClass(message)"
          >
            <div class="message-meta">
              <span class="message-role">{{ roleLabel(message.type) }}</span>
            </div>
            <div class="message-card" :class="cardClass(message)">
              <div
                v-if="message.type === 'ai'"
                class="message-body"
                v-html="renderMarkdown(message.text)"
              ></div>
              <div v-else-if="message.type === 'tool'" class="message-body tool-block">
                <div v-if="toolSummary(message)" class="tool-summary">{{ toolSummary(message) }}</div>
                <div v-if="toolOriginalArgs(message)" class="tool-args-compare">
                  <div class="tool-args-card">
                    <span class="tool-args-label">Original Args</span>
                    <pre>{{ prettyJson(toolOriginalArgs(message)) }}</pre>
                  </div>
                  <div class="tool-args-card">
                    <span class="tool-args-label">Executed Args</span>
                    <pre>{{ prettyJson(toolExecutedArgs(message)) }}</pre>
                  </div>
                </div>
                <div v-if="toolChangedFields(message).length" class="tool-change-list">
                  <span class="tool-args-label">Changed Fields</span>
                  <div
                    v-for="field in toolChangedFields(message)"
                    :key="field.name"
                    class="tool-change-item"
                  >
                    <span>{{ field.name }}</span>
                    <span>{{ field.original }} -> {{ field.executed }}</span>
                  </div>
                </div>
                <div class="tool-result-block">
                  <span class="tool-args-label">Tool Result</span>
                  <pre class="message-body tool-text">{{ toolRawResult(message) }}</pre>
                </div>
              </div>
              <div v-else class="message-body plain-text">{{ message.text }}</div>
            </div>
          </article>

          <article v-if="pendingInterrupt" class="message-row row-ai approval-row">
            <div class="message-meta">
              <span class="message-role">Approval</span>
            </div>
            <section class="message-card card-approval">
              <span class="panel-label">Pending Tool</span>
              <div class="notice-title">{{ pendingInterrupt.tool_name }}</div>
              <p class="notice-text">{{ pendingInterrupt.message }}</p>
              <div v-if="hasEditableApprovalFields" class="approval-form">
                <label
                  v-for="field in pendingInterrupt.editable_fields"
                  :key="field.name"
                  class="approval-field"
                >
                  <span class="approval-label">{{ field.label }}</span>
                  <input
                    v-if="field.input_type === 'number'"
                    :value="approvalDraft[field.name]"
                    class="approval-input"
                    type="number"
                    :required="field.required"
                    :min="field.min ?? undefined"
                    :max="field.max ?? undefined"
                    :step="field.step ?? 1"
                    @input="updateApprovalField(field.name, $event.target.value)"
                  />
                  <textarea
                    v-else
                    :value="approvalDraft[field.name]"
                    class="approval-input approval-textarea"
                    rows="3"
                    :required="field.required"
                    @input="updateApprovalField(field.name, $event.target.value)"
                  ></textarea>
                </label>
                <div class="approval-compare">
                  <div class="approval-compare-card">
                    <span class="approval-compare-label">Original Args</span>
                    <pre>{{ prettyJson(approvalOriginalArgs) }}</pre>
                  </div>
                  <div class="approval-compare-card">
                    <span class="approval-compare-label">Edited Args</span>
                    <pre>{{ prettyJson(approvalEditedArgs) }}</pre>
                  </div>
                </div>
                <div class="approval-change-banner" :class="{ 'approval-change-banner-active': approvalHasChanges }">
                  <span v-if="approvalHasChanges">
                    Changed fields: {{ approvalChangedFields.join(", ") }}
                  </span>
                  <span v-else>No parameter changes yet.</span>
                </div>
              </div>
              <pre v-else>{{ prettyJson(pendingInterrupt.tool_args) }}</pre>
              <div class="interrupt-actions">
                <button type="button" :disabled="isStreaming" @click="resumeExecution(true)">
                  Approve
                </button>
                <button
                  class="ghost-button"
                  type="button"
                  :disabled="isStreaming"
                  @click="resumeExecution(false)"
                >
                  Reject
                </button>
              </div>
            </section>
          </article>
        </section>
      </section>

      <form class="composer" @submit.prevent="sendMessage">
        <textarea
          v-model="messageInput"
          rows="4"
          :disabled="isStreaming"
          placeholder="Example: Please calculate 12 * 9 and ask me before running tools."
          @keydown.enter.exact.prevent="sendMessage"
        ></textarea>
        <div class="composer-actions">
          <button class="ghost-button composer-toggle" type="button" @click="showTools = !showTools">
            {{ showTools ? "Hide Tools" : "Show Tools" }}
          </button>
          <span class="hint">{{ composerHint }}</span>
          <button type="submit" :disabled="isStreaming || !messageInput.trim()">
            {{ isStreaming ? "Working..." : "Send" }}
          </button>
        </div>
      </form>
    </main>

    <main v-else class="chat-layout auth-layout">
      <section class="auth-panel">
        <p class="eyebrow">Account</p>
        <h2>{{ authMode === "login" ? "Sign In" : "Create Account" }}</h2>
        <p class="subtitle">
          Conversations are isolated per account and reload after you sign back in.
        </p>
        <form class="auth-form" @submit.prevent="submitAuth">
          <input
            v-model="authForm.username"
            type="text"
            autocomplete="username"
            placeholder="Username"
          />
          <input
            v-model="authForm.password"
            type="password"
            autocomplete="current-password"
            placeholder="Password"
          />
          <p v-if="authError" class="auth-error">{{ authError }}</p>
          <button type="submit">
            {{ authMode === "login" ? "Sign In" : "Create Account" }}
          </button>
        </form>
        <button class="ghost-button auth-switch" type="button" @click="authMode = authMode === 'login' ? 'register' : 'login'">
          {{ authMode === "login" ? "Need an account?" : "Already have an account?" }}
        </button>
      </section>
    </main>
  </div>
</template>
