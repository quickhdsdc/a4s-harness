<template>
  <section class="ws-telemetry">
    <header class="ws-section-heading">
      <h2>{{ wording("过程数据", "Process data") }}</h2>
      <div class="ws-controls">
        <button
          v-for="media in mediaTypes"
          :key="media.key"
          class="ws-media-trigger"
          :aria-label="media.label"
          :aria-expanded="mediaKind === media.key && hover.visible.value"
          @mouseenter="previewMedia(media.key, $event)"
          @mouseleave="hover.leave"
          @focus="previewMedia(media.key, $event)"
          @blur="hover.leave"
          @click="selectMedia(media.key, $event)"
        >
          {{ media.label }}
        </button>
        <select v-model="mode" :aria-label="wording('数据来源', 'Data source')">
          <option value="recorded">
            {{ wording("采集记录", "Acquired data") }}
          </option>
          <option value="simulation">
            {{ wording("仿真数据", "Simulation data") }}
          </option>
        </select>
        <select
          v-if="mode === 'recorded'"
          v-model="asset"
          :aria-label="wording('数据设备', 'Data asset')"
        >
          <option value="cell">DR-01</option>
          <option value="r1">R1</option>
          <option value="r2">R2</option>
          <option value="fixture">F1</option>
        </select>
        <button :aria-pressed="paused" @click="paused = !paused">
          {{
            paused
              ? wording("继续刷新", "Resume updates")
              : wording("暂停刷新", "Pause updates")
          }}
        </button>
      </div>
    </header>
    <p v-if="error" class="wc-error" role="alert">{{ error }}</p>
    <div class="ws-kpis">
      <button
        v-for="key in cardKeys"
        :key="key"
        :class="{
          selected:
            (hover.visible.value || full) && !mediaKind && selected === key,
        }"
        :aria-expanded="
          (hover.visible.value || full) && !mediaKind && selected === key
        "
        @mouseenter="previewSignal(key, $event)"
        @mouseleave="hover.leave"
        @focus="previewSignal(key, $event)"
        @blur="hover.leave"
        @click="select(key, $event)"
      >
        <span>{{ localized(signal(key)?.label) || key }}</span>
        <strong
          >{{ number(signal(key)?.latest?.value) }}
          <small>{{ signal(key)?.unit }}</small></strong
        >
        <span
          v-if="signal(key)?.latest"
          class="ws-kpi-status"
          :class="signal(key)?.latest?.status"
          >{{
            status(signal(key)?.latest?.status, signal(key)?.latest?.timestamp)
          }}<time v-if="signal(key)?.latest">
            · {{ at(signal(key).latest.timestamp) }}</time
          ></span
        >
      </button>
    </div>
    <Teleport to=".wc" :disabled="!!full">
      <section
        v-if="hover.visible.value || full"
        class="ws-trend"
        :class="{ 'ws-floating-trend': !full }"
        :style="full ? {} : hover.style.value"
        ref="trend"
        :role="full ? 'region' : 'dialog'"
        :aria-label="
          mediaKind
            ? mediaTypes.find((m) => m.key === mediaKind)?.label
            : localized(current?.label)
        "
        tabindex="-1"
        @mouseenter="hover.keep"
        @mouseleave="hover.leave"
      >
        <template v-if="mediaKind">
          <header class="ws-section-heading">
            <h3>{{ mediaTypes.find((m) => m.key === mediaKind)?.label }}</h3>
            <button
              v-if="!full"
              @click="hover.close(true)"
              :aria-label="wording('关闭数据详情', 'Close data detail')"
            >
              ×
            </button>
          </header>
          <p v-if="mediaLoading" class="ws-empty">
            {{ wording("加载中…", "Loading…") }}
          </p>
          <WorkstationSamplePreview
            v-else-if="mediaSample"
            :identifier="mediaSample.id"
            @close="hover.close(true)"
          />
          <p v-else class="ws-empty">{{ wording("暂无样本", "No sample") }}</p>
        </template>
        <template v-else>
          <header class="ws-section-heading">
            <h3>{{ localized(current?.label) }}</h3>
            <div class="ws-controls">
              <select
                v-model="selected"
                :aria-label="wording('信号', 'Signal')"
              >
                <option v-for="s in signals" :key="s.key" :value="s.key">
                  {{ localized(s.label) }} · {{ s.unit }}
                </option>
              </select>
              <select
                v-if="mode === 'recorded'"
                v-model.number="seconds"
                :aria-label="wording('时间范围', 'Time range')"
              >
                <option :value="900">15 min</option>
                <option :value="3600">1 h</option>
                <option :value="86400">24 h</option>
              </select>
              <button v-if="!full" @click="hover.close(true)">
                {{ wording("关闭", "Close") }}
              </button>
            </div>
          </header>
          <WorkstationSignalPlot
            :points="current?.points || []"
            :unit="current?.unit"
            :label="localized(current?.label)"
          />
          <div v-if="current?.latest" class="ws-signal-context">
            <span>{{
              mode === "simulation"
                ? wording("仿真", "Simulation")
                : asset.toUpperCase()
            }}</span
            ><span>{{ current.latest.profile_key }}</span
            ><span>{{ current.latest.condition_key }}</span
            ><span v-if="current.latest.hole_id"
              >{{ wording("孔位", "Hole") }} {{ current.latest.hole_id }}</span
            ><span
              >{{ current.count }}
              {{ wording("个观测值", "observations") }}</span
            >
          </div>
          <details v-if="current?.points?.length">
            <summary>{{ wording("观测记录", "Observations") }}</summary>
            <div class="wc-data-table-scroll">
              <table class="wc-data-table">
                <thead>
                  <tr>
                    <th>{{ wording("采集时间", "Capture time") }}</th>
                    <th>{{ localized(current.label) }} · {{ current.unit }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="(point, i) in current.points.slice(-30).reverse()"
                    :key="i"
                  >
                    <td>{{ new Date(point[0] * 1000).toLocaleString() }}</td>
                    <td>{{ number(point[1]) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </details>
          <div
            v-if="mode === 'recorded' && response?.events?.length"
            class="ws-event-timeline"
          >
            <h3>{{ wording("状态与工序事件", "State & process events") }}</h3>
            <div
              v-for="(event, i) in response.events.slice(-20).reverse()"
              :key="i"
            >
              <time>{{ at(event.timestamp) }}</time
              ><span v-for="(value, key) in event.states" :key="key"
                >{{ key }}: <strong>{{ value }}</strong></span
              >
            </div>
          </div>
        </template>
      </section>
    </Teleport>
  </section>
</template>
<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { api } from "../services/api";
import {
  wording,
  localized,
  workcellLanguage,
} from "../services/workstationLocale";
import WorkstationSignalPlot from "./WorkstationSignalPlot.vue";
import WorkstationSamplePreview from "./WorkstationSamplePreview.vue";
import { useWorkstationHover } from "../services/useWorkstationHover";
const props = defineProps<{ snapshot: any; full?: boolean }>();
const emit = defineEmits(["context"]);
const mode = ref("recorded"),
  asset = ref("cell"),
  paused = ref(false),
  seconds = ref(900),
  selected = ref("spindle_speed"),
  trend = ref<HTMLElement>(),
  response = ref<any>(null),
  error = ref("");
const hover = useWorkstationHover(trend),
  schema = ref<any[]>([]),
  mediaKind = ref(""),
  mediaSample = ref<any>(null),
  mediaLoading = ref(false);
const mediaTypes = computed(() => [
  { key: "image", label: wording("图像", "Images") },
  { key: "video", label: wording("视频", "Video") },
  { key: "audio", label: wording("音频", "Audio") },
  { key: "vibration", label: wording("振动", "Vibration") },
]);
const history = ref<Record<string, number[][]>>({});
const cardKeys = computed(() =>
  props.full
    ? [
        "spindle_speed",
        "feed_rate",
        "drilling_force",
        "drilling_torque",
        "riveting_force",
        "clamp_force",
        "displacement",
      ]
    : ["spindle_speed", "feed_rate", "clamp_force", "drilling_torque"],
);
const signals = computed(() => {
  const specs = response.value?.signals || schema.value;
  if (mode.value === "recorded") return specs;
  return specs.map((s: any) => {
    const value = props.snapshot.state.telemetry[s.key];
    const points = history.value[s.key] || [];
    return {
      ...s,
      points,
      count: points.length,
      latest:
        typeof value === "number"
          ? {
              value,
              status: "simulation",
              timestamp: Date.parse(props.snapshot.state.updated_at) / 1000,
              profile_key: props.snapshot.state.profile_key,
              condition_key: props.snapshot.state.condition_key,
            }
          : null,
    };
  });
});
const signal = (key: string) =>
  signals.value.find((s: any) => s.key === key) || {
    key,
    label: (
      {
        spindle_speed: { zh: "主轴转速", en: "Spindle speed" },
        feed_rate: { zh: "进给速度", en: "Feed rate" },
        clamp_force: { zh: "压脚夹紧力", en: "Clamping force" },
        drilling_torque: { zh: "钻削扭矩", en: "Drilling torque" },
      } as any
    )[key] || { zh: key, en: key },
    unit: "",
    latest: null,
    points: [],
  };
const current = computed(() => signal(selected.value));
const number = (value: any) =>
  typeof value === "number" && Number.isFinite(value)
    ? new Intl.NumberFormat(
        workcellLanguage.value === "zh" ? "zh-CN" : "en-GB",
        { maximumFractionDigits: 3 },
      ).format(value)
    : "—";
const at = (value: number) => new Date(value * 1000).toLocaleTimeString();
const now = ref(Date.now() / 1000);
const status = (key: string, timestamp?: number) =>
  error.value
    ? wording("连接中断", "Unavailable")
    : key === "live" && timestamp && now.value - timestamp > 10
      ? wording("已过期", "Stale")
      : {
          live: wording("实时", "Live"),
          recorded: wording("记录", "Recorded"),
          stale: wording("已过期", "Stale"),
          simulation: wording("仿真", "Simulation"),
        }[key] || wording("无采集值", "No reading");
let disposed = false,
  timer: ReturnType<typeof setTimeout> | undefined,
  busy = false,
  generation = 0;
async function load() {
  if (busy || disposed || paused.value || document.hidden) return;
  busy = true;
  const id = ++generation;
  try {
    const { data } = await api.get<any>("/api/workstation/telemetry", {
      params: {
        asset: asset.value,
        execution_id: props.snapshot.state.execution_id,
        seconds: seconds.value,
        profile_key: props.snapshot.state.profile_key,
        condition_key: props.snapshot.state.condition_key,
      },
      timeout: 30000,
    });
    if (id === generation && !disposed) {
      response.value = data;
      schema.value = data.signals.map((s: any) => ({
        ...s,
        latest: null,
        points: [],
        count: 0,
      }));
      error.value = "";
    }
  } catch (e: any) {
    if (!disposed) error.value = e.message;
  } finally {
    busy = false;
  }
}
async function poll() {
  now.value = Date.now() / 1000;
  await load();
  if (!disposed) timer = setTimeout(poll, 2000);
}
function select(key: string, event: Event) {
  if (
    !props.full &&
    hover.pinned.value &&
    !mediaKind.value &&
    selected.value === key
  ) {
    hover.close();
    return;
  }
  mediaKind.value = "";
  selected.value = key;
  if (!props.full) void hover.open(event.currentTarget as HTMLElement, true);
}
function previewSignal(key: string, event: Event) {
  if (props.full) return;
  hover.hover(event.currentTarget as HTMLElement, () => {
    mediaKind.value = "";
    selected.value = key;
  });
}
let mediaGeneration = 0;
async function loadMedia(key: string) {
  const id = ++mediaGeneration;
  mediaKind.value = key;
  mediaSample.value = null;
  mediaLoading.value = true;
  try {
    const { data } = await api.get<any[]>("/api/workstation/data/samples", {
      params: {
        modality: key,
        asset: asset.value,
        execution_id: props.snapshot.state.execution_id,
        profile_key: props.snapshot.state.profile_key,
        condition_key: props.snapshot.state.condition_key,
        origin: mode.value,
        limit: 1,
      },
    });
    if (id === mediaGeneration) mediaSample.value = data[0] || null;
  } catch (e: any) {
    if (id === mediaGeneration) error.value = e.message;
  } finally {
    if (id === mediaGeneration) mediaLoading.value = false;
  }
}
function selectMedia(key: string, event: Event) {
  if (!props.full && hover.pinned.value && mediaKind.value === key) {
    hover.close();
    return;
  }
  void loadMedia(key);
  if (!props.full) void hover.open(event.currentTarget as HTMLElement, true);
}
function previewMedia(key: string, event: Event) {
  if (props.full) return;
  hover.hover(event.currentTarget as HTMLElement, () => void loadMedia(key));
}
watch(
  () => [
    mode.value,
    asset.value,
    seconds.value,
    props.snapshot.state.execution_id,
    props.snapshot.state.profile_key,
    props.snapshot.state.condition_key,
  ],
  () => {
    generation++;
    mediaGeneration++;
    hover.close();
    response.value = null;
    history.value = {};
    void load();
  },
);
watch(
  () => [mode.value, asset.value, props.snapshot.state.execution_id],
  () =>
    emit("context", {
      mode: mode.value,
      asset: asset.value,
      execution_id: props.snapshot.state.execution_id,
    }),
  { immediate: true },
);
watch(
  () => props.snapshot.state.updated_at,
  () => {
    const time = Date.parse(props.snapshot.state.updated_at) / 1000;
    for (const [key, value] of Object.entries(props.snapshot.state.telemetry)) {
      if (typeof value === "number") {
        const points = history.value[key] || [];
        if (points.at(-1)?.[0] !== time)
          history.value[key] = [...points, [time, value]].slice(-600);
      }
    }
  },
  { immediate: true },
);
onMounted(poll);
onUnmounted(() => {
  disposed = true;
  generation++;
  mediaGeneration++;
  clearTimeout(timer);
});
</script>
