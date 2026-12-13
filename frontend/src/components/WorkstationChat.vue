<template>
  <aside class="wc-chat" :aria-label="wt('assistant')">
    <header class="wc-chat-header">
      <span class="wc-assistant-mark" aria-hidden="true">a</span>
      <div>
        <h2>{{ wt("assistant") }}</h2>
        <p>{{ wt("assistantSub") }}</p>
      </div>
      <span
        class="wc-chat-indicator"
        :class="connection"
        :title="
          wt(
            connection === 'connected' ? 'agentConnected' : 'agentDisconnected',
          )
        "
      ></span>
    </header>
    <div
      ref="log"
      class="wc-chat-log"
      role="log"
      aria-live="polite"
      aria-relevant="additions text"
    >
      <div class="wc-welcome">
        <span class="wc-small-label">A4S</span>
        <p>{{ wt("welcome") }}</p>
      </div>
      <div class="wc-quick-prompts">
        <button
          v-for="key in ['askParameters', 'askSpeed', 'askState']"
          :key="key"
          :disabled="busy || connection !== 'connected'"
          @click="send(wt(key))"
        >
          {{ wt(key) }}<span aria-hidden="true">↗</span>
        </button>
      </div>
      <article
        v-for="(message, index) in messages"
        :key="index"
        class="wc-chat-message"
        :class="message.role"
      >
        <small>{{
          message.role === "user" ? wt("operator") : wt("assistant")
        }}</small>
        <p>
          <template v-for="(part, i) in parts(message.content)" :key="i"
            ><strong v-if="part.type === 'strong'">{{ part.text }}</strong
            ><code v-else-if="part.type === 'code'">{{ part.text }}</code
            ><template v-else>{{ part.text }}</template></template
          >
        </p>
      </article>
      <details v-if="tools.length" class="wc-tool-evidence">
        <summary>
          {{ wt("toolEvidence") }} <span>{{ tools.length }}</span>
        </summary>
        <div v-for="tool in tools" :key="tool.id">
          <strong
            >{{ tool.name }} ·
            {{ wt(tool.done ? "toolFinished" : "toolRunning") }}</strong
          >
          <pre>{{ tool.result || tool.args }}</pre>
        </div>
      </details>
      <div v-if="approval" class="wc-agent-approval">
        <p>{{ approval }}</p>
        <button @click="answer('Approve')">{{ wt("approve") }}</button
        ><button @click="answer('Refuse')">{{ wt("refuse") }}</button>
      </div>
      <p v-if="busy && !approval" class="wc-thinking" role="status">
        <span aria-hidden="true"></span>{{ wt("thinking") }}
      </p>
      <p v-if="error" class="wc-chat-error" role="alert">{{ error }}</p>
    </div>
    <div class="wc-chat-compose">
      <p class="wc-compose-status">
        {{
          wt(
            connection === "connected"
              ? "agentConnected"
              : connection === "connecting"
                ? "connecting"
                : "agentDisconnected",
          )
        }}<button v-if="connection === 'disconnected'" @click="connect">
          {{ wt("reconnect") }}</button
        ><button
          v-if="busy"
          @click="socket?.send(JSON.stringify({ type: 'stop' }))"
        >
          {{ wt("stop") }}
        </button>
      </p>
      <form @submit.prevent="send(input)">
        <label class="wc-sr-only" for="workstation-question">{{
          wt("askPlaceholder")
        }}</label
        ><textarea
          id="workstation-question"
          v-model="input"
          :placeholder="wt('askPlaceholder')"
          rows="3"
          :disabled="connection !== 'connected' || busy"
          @keydown.enter.exact="onEnter"
        ></textarea
        ><button
          type="submit"
          :disabled="!input.trim() || busy || connection !== 'connected'"
          :aria-label="wt('send')"
        >
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            aria-hidden="true"
          >
            <path d="M12 19V5M5 12l7-7 7 7" />
          </svg>
        </button>
      </form>
      <small>{{
        wording(
          "Enter 发送，Shift + Enter 换行",
          "Enter to send, Shift + Enter for a new line",
        )
      }}</small>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, nextTick } from "vue";
import { wt, wording, workcellLanguage } from "../services/workstationLocale";
import { useEnvStore } from "../stores/environmentStore";
const emit = defineEmits(["complete"]);
const props = defineProps<{ measurementContext?: any }>();
const env = useEnvStore();
const input = ref(""),
  busy = ref(false),
  error = ref(""),
  approval = ref("");
const connection = ref("connecting"),
  log = ref<HTMLElement | null>(null);
const messages = ref<{ role: string; content: string }[]>([]),
  tools = ref<any[]>([]);
let socket: WebSocket | null = null,
  disposed = false,
  replyCount = 0;
function parts(text: string) {
  return text
    .split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/g)
    .map((value) =>
      value.startsWith("**")
        ? { type: "strong", text: value.slice(2, -2) }
        : value.startsWith("`")
          ? { type: "code", text: value.slice(1, -1) }
          : { type: "text", text: value },
    );
}
function scroll() {
  nextTick(() => {
    if (log.value) log.value.scrollTop = log.value.scrollHeight;
  });
}
function connect() {
  if (disposed) return;
  if (socket) {
    socket.onclose = null;
    socket.close();
  }
  connection.value = "connecting";
  error.value = "";
  const base = new URL(env.backendUrl || location.origin);
  base.protocol = base.protocol === "https:" ? "wss:" : "ws:";
  base.pathname = "/ws/chat";
  base.search = "";
  base.hash = "";
  socket = new WebSocket(base.toString());
  socket.onopen = () => {
    connection.value = "connected";
  };
  socket.onclose = () => {
    connection.value = "disconnected";
    busy.value = false;
    approval.value = "";
  };
  socket.onerror = () => {
    connection.value = "disconnected";
  };
  socket.onmessage = (event) => {
    let frame: any;
    try {
      frame = JSON.parse(event.data);
    } catch {
      return;
    }
    if (frame.type === "assistant_message") {
      messages.value.push({ role: "assistant", content: frame.content });
      replyCount++;
    }
    if (frame.type === "tool_call") {
      if (frame.tool_name === "ask_user" && frame.tool_status === "called")
        approval.value = frame.tool_args?.question || "";
      let tool = tools.value.find((t) => t.id === frame.tool_call_id);
      if (!tool) {
        tool = { id: frame.tool_call_id, name: frame.tool_name };
        tools.value.push(tool);
      }
      Object.assign(tool, {
        done: frame.tool_status === "completed",
        args: JSON.stringify(frame.tool_args || {}, null, 2),
        result: frame.tool_result,
      });
    }
    if (frame.type === "error") {
      error.value = frame.content;
      busy.value = false;
      approval.value = "";
    }
    if (["complete", "awaiting_input", "stopped"].includes(frame.type)) {
      if (!replyCount && (frame.result || frame.content))
        messages.value.push({
          role: "assistant",
          content: frame.result || frame.content,
        });
      busy.value = false;
      approval.value = "";
      emit("complete");
    }
    scroll();
  };
}
function send(text: string) {
  if (!text.trim() || busy.value || socket?.readyState !== WebSocket.OPEN)
    return;
  messages.value.push({ role: "user", content: text.trim() });
  busy.value = true;
  error.value = "";
  replyCount = 0;
  socket.send(
    JSON.stringify({
      message: text.trim(),
      workstation_context: {
        aas_id_short: "DualRobotDrillingRivetingCell01",
        language: workcellLanguage.value,
        measurements: props.measurementContext,
      },
    }),
  );
  input.value = "";
  scroll();
}
function answer(value: string) {
  socket?.send(JSON.stringify({ message: value }));
  approval.value = "";
}
function onEnter(event: KeyboardEvent) {
  if (!event.isComposing) {
    event.preventDefault();
    send(input.value);
  }
}
onMounted(connect);
onUnmounted(() => {
  disposed = true;
  if (socket) {
    socket.onclose = null;
    socket.close();
  }
});
</script>
