<template>
  <section class="wc-data-page">
    <header class="wc-data-intro">
      <h2>{{ wording("多模态数据接入", "Multimodal data intake") }}</h2>
      <p class="wc-data-preparation">
        {{
          wording(
            "依据《多模态数据格式与类型总表》。文件样本与 HTTP 推送已可入库；设备、消息总线和外部数据库适配器为待接入状态。",
            "Based on the supplied multimodal catalog. File samples and HTTP push can be stored; device, message-bus and external database adapters remain reserved.",
          )
        }}
      </p>
    </header>
    <div v-if="error" class="wc-error" role="alert">
      {{ workcellError(error) }}<button @click="load">{{ wt("retry") }}</button>
    </div>
    <p v-if="notice" class="wc-notice" role="status">{{ localized(notice) }}</p>
    <p v-if="!info" class="wc-empty">
      {{
        wording(
          "正在读取数据契约与数据库…",
          "Reading data contracts and storage…",
        )
      }}
    </p>
    <template v-else>
      <div class="wc-data-summary">
        <strong>{{
          info.storage.ready
            ? wording("数据目录已就绪", "Data catalog ready")
            : wording("数据目录不可用", "Data catalog unavailable")
        }}</strong
        ><span
          >{{ info.storage.backend }} · {{ info.storage.sample_count }}
          {{ wording("条样本记录", "sample records") }}</span
        ><span
          >{{ info.contracts.length }}
          {{ wording("类数据契约", "data contracts") }}</span
        ><button @click="load" :disabled="busy">{{ wt("refresh") }}</button>
      </div>
      <div
        class="wc-modality-list"
        role="group"
        :aria-label="wording('数据类别', 'Data modalities')"
      >
        <button
          v-for="contract in info.contracts"
          :key="contract.key"
          :class="{ selected: modality === contract.key }"
          :aria-pressed="modality === contract.key"
          :disabled="busy"
          @click="selectModality(contract.key)"
        >
          <span
            >{{ localized(contract.label)
            }}<b
              >{{ sourceFor(contract.key)?.sample_count || 0 }}
              {{ wording("条", "records") }}</b
            ></span
          ><small>{{ contract.formats.join(" / ") }}</small>
        </button>
      </div>
      <section class="wc-data-section">
        <header>
          <h2>
            {{ wording("数据源配置", "Data source configuration") }} ·
            {{ localized(contract.label) }}
          </h2>
          <span class="wc-chip">{{ adapterState }}</span>
        </header>
        <p>{{ localized(contract.description) }}</p>
        <form class="wc-data-form" @submit.prevent="saveSource">
          <label
            >{{ wording("接入方式", "Transport")
            }}<select v-model="config.adapter">
              <option
                v-for="adapter in adapters"
                :key="adapter.key"
                :value="adapter.key"
              >
                {{ localized(adapter.label) }}
              </option>
            </select></label
          >
          <label
            >{{ wording("关联设备 / AAS 资源", "Associated AAS resource")
            }}<select v-model="config.asset">
              <option v-for="r in resources" :key="r.key" :value="r.key">
                {{ localized(r.label) }}
              </option>
            </select></label
          >
          <label v-if="['mqtt', 'opcua'].includes(config.adapter)" class="full"
            >{{ wording("服务地址", "Service endpoint")
            }}<input
              v-model.trim="config.endpoint"
              :placeholder="
                config.adapter === 'mqtt'
                  ? 'mqtt://host:1883'
                  : 'opc.tcp://host:4840'
              "
              maxlength="500"
          /></label>
          <label v-if="config.adapter === 'mqtt'" class="full"
            >{{ wording("主题 / 通道", "Topic / channel")
            }}<input v-model.trim="config.topic" maxlength="200"
          /></label>
          <label v-if="config.adapter === 'database'" class="full"
            >{{ wording("数据库连接配置引用", "Database connection reference")
            }}<input
              v-model.trim="config.connection_ref"
              placeholder="A4S_DATA_WORKCELL_DB"
              pattern="A4S_DATA_[A-Z0-9_]{1,70}"
              maxlength="80"
            /><small>{{
              wording(
                "填写服务器环境变量名称；账号和连接串在服务器配置中管理。此适配器尚未执行连接或同步。",
                "Enter a server environment-variable name. Credentials and connection strings stay in server configuration. This adapter does not connect or synchronize yet.",
              )
            }}</small></label
          >
          <div
            v-if="['database', 'mqtt', 'opcua'].includes(config.adapter)"
            class="wc-data-placeholder full"
          >
            {{
              wording(
                "接口预留：可保存配置，尚未连接设备或外部数据库。",
                "Reserved adapter: configuration can be saved; no device or external database is connected.",
              )
            }}
          </div>
          <div
            v-if="config.adapter === 'http_push'"
            class="full wc-data-preview"
          >
            <template v-if="['process', 'robot_state'].includes(modality)"
              >POST {{ env.backendUrl }}/api/workstation/data/stream/{{
                modality
              }}
              · JSON<br
            /></template>
            POST {{ env.backendUrl }}/api/workstation/data/ingest/{{ modality
            }}<br />{{
              wording(
                "multipart/form-data：file + metadata（JSON），与下方样本入库使用同一校验流程。",
                "multipart/form-data: file + metadata (JSON), using the same validation as sample upload below.",
              )
            }}
          </div>
          <div class="wc-data-form-actions">
            <button
              type="button"
              :disabled="busy || !sourceDirty"
              @click="discardSource"
            >
              {{ wt("discard") }}</button
            ><button class="wc-primary" :disabled="busy || !sourceDirty">
              {{ wording("保存数据源配置", "Save data source") }}
            </button>
          </div>
        </form>
      </section>
      <section class="wc-data-section">
        <header>
          <h2>
            {{
              wording(
                "样本文件与关联元数据",
                "Sample file & association metadata",
              )
            }}
          </h2>
          <span class="wc-chip">{{ contract.formats.join(" / ") }}</span>
        </header>
        <p>
          {{
            wording(
              "原始文件与上下文一起入库。缺少采集时间、采样率、单位或标定信息时，会记录缺失项，不推断为有效测量。",
              "Store the original file with its context. Missing capture time, sampling rate, units or calibration is recorded explicitly and is not inferred to be valid measurement data.",
            )
          }}
        </p>
        <form class="wc-data-form" @submit.prevent="upload">
          <label class="full"
            >{{ wording("选择样本文件", "Select sample file")
            }}<input
              :key="modality"
              type="file"
              :accept="contract.extensions.join(',')"
              @change="chooseFile"
              :disabled="busy"
              required
          /></label>
          <label
            >{{ wording("工艺配置", "PCD configuration")
            }}<select v-model="metadata.profile_key">
              <option
                v-for="p in snapshot.profiles"
                :key="p.key"
                :value="p.key"
              >
                {{ p.document }}
              </option>
            </select></label
          >
          <label
            >{{ wording("叠层工况", "Stack condition")
            }}<select v-model="metadata.condition_key">
              <option
                v-for="(c, key) in metadataProfile.conditions"
                :key="key"
                :value="key"
              >
                {{ wording("工况", "Case") }} {{ c.index }} ·
                {{ c.stated_total_mm }} mm
              </option>
            </select></label
          >
          <label
            >{{ wording("执行批次标识", "Execution ID")
            }}<input
              v-model.trim="metadata.execution_id"
              maxlength="100"
              required
          /></label>
          <label
            >{{ wording("数据性质", "Data origin")
            }}<select v-model="metadata.data_origin">
              <option value="unspecified">
                {{ wording("未声明", "Unspecified") }}
              </option>
              <option value="recorded">
                {{ wording("采集记录", "Recorded data") }}
              </option>
              <option value="simulation">
                {{ wording("仿真数据", "Simulation") }}
              </option>
            </select></label
          >
          <label
            >{{ wording("工件编号（可选）", "Workpiece ID (optional)")
            }}<input v-model.trim="metadata.workpiece_id" maxlength="120"
          /></label>
          <label
            >{{ wording("孔位编号（可选）", "Hole ID (optional)")
            }}<input v-model.number="metadata.hole_id" type="number" min="1"
          /></label>
          <label
            >{{
              wording(
                "采集时间（当地时间，可选）",
                "Capture time (local, optional)",
              )
            }}<input v-model="captureTime" type="datetime-local" step=".001"
          /></label>
          <label v-if="['audio', 'vibration', 'robot_state'].includes(modality)"
            >{{ wording("采样率 Hz（可选）", "Sampling rate Hz (optional)")
            }}<input
              v-model.number="metadata.sample_rate_hz"
              type="number"
              min="0.001"
              step="any"
          /></label>
          <label v-if="['audio', 'vibration'].includes(modality)"
            >{{ wording("通道数量（可选）", "Channels (optional)")
            }}<input
              v-model.number="metadata.channels"
              type="number"
              min="1"
              max="128"
          /></label>
          <label
            v-if="['vibration', 'robot_state', 'process'].includes(modality)"
            >{{ wording("信号单位（可选）", "Signal units (optional)")
            }}<input
              v-model.trim="metadata.units"
              maxlength="200"
              placeholder="r/min, mm/min, N"
          /></label>
          <label
            v-if="
              ['image', 'video', 'vibration', 'robot_state'].includes(modality)
            "
            >{{ wording("标定版本（可选）", "Calibration version (optional)")
            }}<input
              v-model.trim="metadata.calibration_version"
              maxlength="120"
          /></label>
          <label v-if="modality === 'vibration'"
            >{{ wording("传感器位置（可选）", "Sensor placement (optional)")
            }}<input v-model.trim="metadata.sensor_position" maxlength="200"
          /></label>
          <label v-if="modality === 'annotation'"
            >{{ wording("标注版本（可选）", "Annotation version (optional)")
            }}<input v-model.trim="metadata.label_version" maxlength="120"
          /></label>
          <div class="wc-data-form-actions">
            <button type="button" :disabled="busy" @click="useCurrentContext">
              {{
                wording("使用当前工序上下文", "Use current process context")
              }}</button
            ><button
              class="wc-primary"
              :disabled="
                busy ||
                !file ||
                sourceDirty ||
                !['manual_upload', 'http_push'].includes(source.config.adapter)
              "
            >
              {{
                busy
                  ? wording("正在校验与入库…", "Validating & storing…")
                  : wording("校验并入库", "Validate & store")
              }}
            </button>
          </div>
        </form>
      </section>
      <section class="wc-data-section">
        <header>
          <h2>
            {{ wording("已入库样本", "Stored samples") }} ·
            {{ localized(contract.label) }}
          </h2>
          <small>{{ wording("最近 50 条", "Latest 50") }}</small>
        </header>
        <p v-if="recordsLoading" role="status">
          {{ wording("加载中…", "Loading…") }}
        </p>
        <p v-else-if="!records.length" class="wc-data-preparation">
          {{
            wording(
              "尚无此类数据记录。接入后可按设备、工艺版本、工况和执行批次追溯。",
              "No records for this modality yet. Stored samples retain asset, PCD revision, stack condition and execution context.",
            )
          }}
        </p>
        <div v-else class="wc-data-table-scroll">
          <table class="wc-data-table">
            <thead>
              <tr>
                <th>{{ wording("文件 / 采集信息", "File / capture") }}</th>
                <th>{{ wording("工艺上下文", "Process context") }}</th>
                <th>{{ wording("元数据状态", "Metadata status") }}</th>
                <th>{{ wording("原始文件", "Original file") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="record in records" :key="record.id">
                <td>
                  {{ record.filename
                  }}<small
                    >{{ Math.round((record.bytes / 1024) * 10) / 10 }} KB ·
                    {{ record.sha256.slice(0, 12) }}</small
                  ><small>{{
                    record.metadata.capture_time ||
                    wording("未提供采集时间", "Capture time not provided")
                  }}</small>
                </td>
                <td>
                  {{ record.metadata.profile_key }} ·
                  {{ record.metadata.condition_key
                  }}<small>{{ record.metadata.execution_id }}</small>
                </td>
                <td>
                  <span
                    :class="{
                      'wc-data-quality': record.metadata.quality_flags.length,
                    }"
                    >{{
                      record.metadata.quality_flags.length
                        ? wording("元数据待补全", "Metadata incomplete")
                        : wording("基础元数据齐备", "Basic metadata present")
                    }}</span
                  ><small
                    v-for="flag in record.metadata.quality_flags"
                    :key="flag"
                    >{{ flagLabel(flag) }}</small
                  >
                </td>
                <td>
                  <button @click="previewId = record.id">
                    {{ wording("分析", "Analyze") }}
                  </button>
                  <a
                    :href="`${env.backendUrl}/api/workstation/data/samples/${record.id}/content`"
                    target="_blank"
                    rel="noopener noreferrer"
                    >{{ wording("查看 / 下载", "View / download") }} ↗</a
                  >
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
      <WorkstationSamplePreview
        v-if="previewId"
        :identifier="previewId"
        @close="previewId = ''"
      />
    </template>
  </section>
</template>
<script setup lang="ts">
import { ref, computed, watch, onMounted } from "vue";
import { api } from "../services/api";
import { useEnvStore } from "../stores/environmentStore";
import WorkstationSamplePreview from "./WorkstationSamplePreview.vue";
import {
  wording,
  localized,
  wt,
  workcellError,
} from "../services/workstationLocale";
const props = defineProps<{ snapshot: any }>(),
  env = useEnvStore();
const info = ref<any>(null),
  error = ref(""),
  notice = ref<any>(null),
  busy = ref(false),
  modality = ref("image"),
  file = ref<File | null>(null);
const records = ref<any[]>([]),
  recordsLoading = ref(false),
  previewId = ref(""),
  drafts = ref<Record<string, any>>({}),
  captureTime = ref("");
const metadata = ref<any>({
  profile_key: props.snapshot.state.profile_key,
  condition_key: props.snapshot.state.condition_key,
  execution_id: props.snapshot.state.execution_id,
  workpiece_id: props.snapshot.state.workpiece || "",
  hole_id: null,
  sample_rate_hz: null,
  channels: null,
  units: "",
  calibration_version: "",
  sensor_position: "",
  label_version: "",
  data_origin: "unspecified",
});
const adapters = [
  { key: "manual_upload", label: { zh: "文件样本上传", en: "File upload" } },
  { key: "http_push", label: { zh: "HTTP 数据推送", en: "HTTP push" } },
  {
    key: "database",
    label: { zh: "外部数据库（预留）", en: "External database (reserved)" },
  },
  { key: "mqtt", label: { zh: "MQTT（预留）", en: "MQTT (reserved)" } },
  { key: "opcua", label: { zh: "OPC UA（预留）", en: "OPC UA (reserved)" } },
];
const resources = [
  { key: "cell", label: { zh: "DR-01 工作站", en: "DR-01 workstation" } },
  { key: "r1", label: { zh: "R1 制孔机器人", en: "R1 tool robot" } },
  { key: "r2", label: { zh: "R2 顶紧机器人", en: "R2 backing robot" } },
  {
    key: "fixture",
    label: { zh: "F1 工装与测量", en: "F1 fixture & metrology" },
  },
];
const source = computed(() => sourceFor(modality.value)),
  config = computed(() => drafts.value[modality.value]),
  contract = computed(() =>
    info.value?.contracts.find((c: any) => c.key === modality.value),
  );
const sourceDirty = computed(
  () =>
    !!source.value &&
    JSON.stringify(config.value) !== JSON.stringify(source.value.config),
);
const adapterState = computed(() =>
  source.value?.adapter_state === "reserved"
    ? wording("适配器待接入", "Adapter reserved")
    : source.value?.sample_count
      ? wording("已有入库样本", "Samples received")
      : wording("等待样本", "Awaiting samples"),
);
const metadataProfile = computed(
  () =>
    props.snapshot.profiles.find(
      (p: any) => p.key === metadata.value.profile_key,
    ) || props.snapshot.profiles[0],
);
function sourceFor(key: string) {
  return info.value?.sources.find((s: any) => s.modality === key);
}
function discardSource() {
  drafts.value[modality.value] = JSON.parse(
    JSON.stringify(source.value.config),
  );
}
let loadGeneration = 0;
async function load() {
  const generation = ++loadGeneration;
  recordsLoading.value = true;
  error.value = "";
  try {
    const [status, items] = await Promise.all([
      api.get<any>("/api/workstation/data"),
      api.get<any[]>("/api/workstation/data/samples", {
        params: { modality: modality.value },
      }),
    ]);
    if (generation !== loadGeneration) return;
    info.value = status.data;
    for (const s of status.data.sources)
      if (!drafts.value[s.modality])
        drafts.value[s.modality] = JSON.parse(JSON.stringify(s.config));
    records.value = items.data;
  } catch (e: any) {
    if (generation === loadGeneration) error.value = e.message;
  } finally {
    if (generation === loadGeneration) recordsLoading.value = false;
  }
}
async function selectModality(key: string) {
  previewId.value = "";
  records.value = [];
  modality.value = key;
  file.value = null;
  notice.value = null;
  await load();
}
async function saveSource() {
  busy.value = true;
  error.value = "";
  notice.value = null;
  try {
    const { data } = await api.put<any>(
      `/api/workstation/data/sources/${modality.value}`,
      { expected_revision: source.value.revision, config: config.value },
    );
    if (data.recording_warning) throw new Error(data.recording_warning);
    await load();
    notice.value = {
      zh: "数据源配置已保存。预留适配器不会被标记为已连接。",
      en: "Data source configuration saved. Reserved adapters remain unconnected.",
    };
  } catch (e: any) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}
function chooseFile(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0] || null;
}
function useCurrentContext() {
  metadata.value.profile_key = props.snapshot.state.profile_key;
  metadata.value.condition_key = props.snapshot.state.condition_key;
  metadata.value.execution_id = props.snapshot.state.execution_id;
  metadata.value.workpiece_id = props.snapshot.state.workpiece || "";
  metadata.value.hole_id = props.snapshot.state.selected_hole;
}
async function upload() {
  if (!file.value) return;
  busy.value = true;
  error.value = "";
  notice.value = null;
  try {
    const context = {
      ...metadata.value,
      asset: source.value.config.asset,
      source_revision: source.value.revision,
      capture_time: captureTime.value
        ? new Date(captureTime.value).toISOString()
        : null,
    };
    for (const key of ["hole_id", "channels", "sample_rate_hz"])
      if (context[key] === "") context[key] = null;
    const body = new FormData();
    body.append("file", file.value);
    body.append("metadata", JSON.stringify(context));
    const { data } = await api.post<any>(
      `/api/workstation/data/ingest/${modality.value}`,
      body,
      { timeout: 120000 },
    );
    if (data.recording_warning) throw new Error(data.recording_warning);
    await load();
    notice.value = {
      zh: "样本文件、校验值与关联元数据已入库。",
      en: "Sample, checksum and association metadata stored.",
    };
  } catch (e: any) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}
function flagLabel(flag: string) {
  return (
    (
      {
        missing_capture_time: wording("缺少采集时间", "Capture time missing"),
        missing_sample_rate: wording("缺少采样率", "Sampling rate missing"),
        calibration_not_provided: wording(
          "未提供标定信息",
          "Calibration not provided",
        ),
        units_not_provided: wording("未提供单位", "Units not provided"),
      } as any
    )[flag] || flag
  );
}
watch(
  () => metadata.value.profile_key,
  () => {
    if (!metadataProfile.value.conditions[metadata.value.condition_key])
      metadata.value.condition_key = Object.keys(
        metadataProfile.value.conditions,
      )[0];
  },
);
onMounted(load);
</script>
