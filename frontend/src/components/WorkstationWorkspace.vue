<template>
  <div
    ref="layout"
    class="wc"
    :class="{ 'wc-dragging': split.dragging.value }"
    :style="split.style.value"
  >
    <main class="wc-workspace">
      <header class="wc-page-header">
        <div>
          <div class="wc-breadcrumb">
            A4S <span>/</span> {{ wt("subtitle") }}
          </div>
          <h1>{{ wt("title") }}</h1>
          <p>
            DR-01 <span>·</span>
            {{ wording("壁板装配单元", "Panel assembly cell") }} <span>·</span>
            {{ wording("流程仿真", "Workflow simulation") }}
          </p>
        </div>
        <div class="wc-header-status">
          <span class="wc-connection" :class="{ offline: !!error }"
            ><i></i
            >{{
              wt(error ? "offline" : data ? "connected" : "connecting")
            }}</span
          ><small v-if="data"
            >{{ wt("revision") }} {{ data.state.revision }} ·
            {{ time(data.observed_at) }}</small
          ><button
            class="wc-icon-button"
            @click="refresh"
            :disabled="busy"
            :aria-label="wt('refresh')"
          >
            <svg
              viewBox="0 0 24 24"
              width="18"
              height="18"
              fill="none"
              stroke="currentColor"
              stroke-width="1.7"
              aria-hidden="true"
            >
              <path d="M20 7v5h-5M4 17v-5h5" />
              <path
                d="M6.1 7a7 7 0 0 1 11.6-1L20 9M4 15l2.3 3A7 7 0 0 0 18 17"
              />
            </svg>
          </button>
        </div>
      </header>
      <nav
        class="wc-tabs"
        :aria-label="wording('工作站页面', 'Workstation pages')"
      >
        <button
          v-for="tab in tabs"
          :key="tab"
          :class="{ active: activeTab === tab }"
          :aria-current="activeTab === tab ? 'page' : undefined"
          @click="activeTab = tab"
        >
          {{ wt(tab)
          }}<span v-if="tab === 'evidence' && data">{{
            data.state.events.length
          }}</span>
        </button>
      </nav>
      <div v-if="!data" class="wc-empty">
        <h2>{{ wt(error ? "unavailable" : "loading") }}</h2>
        <p v-if="error">{{ workcellError(error) }}</p>
        <button class="wc-primary" @click="refresh">{{ wt("retry") }}</button>
      </div>
      <template v-else>
        <div v-if="error" class="wc-error" role="alert">
          {{ workcellError(error)
          }}<button @click="refresh">{{ wt("refresh") }}</button>
        </div>
        <p v-if="notice" class="wc-notice" role="status">{{ wt(notice) }}</p>
        <div
          v-if="state.phase === 'fault'"
          class="wc-fault-banner"
          role="alert"
        >
          <div>
            <strong>{{ wt(state.fault) }}</strong>
            <p>{{ wt("faultNote") }}</p>
          </div>
          <button @click="perform('recover')" :disabled="busy">
            {{ wt("recover") }}
          </button>
        </div>
        <template v-if="activeTab === 'overview'">
          <WorkstationProfiles
            v-if="data.profiles?.length"
            :profiles="data.profiles"
            :aas-id="data.aas_id"
            :submodel-id="data.profiles_id"
            :active-key="state.profile_key"
            :active-condition="state.condition_key"
            :busy="busy"
            :phase="state.phase"
            :dirty="dirty"
            @apply="applyProfile"
          />
          <div class="wc-overview-grid">
            <section class="wc-visual-column">
              <WorkstationTwin
                :state="state"
                :selected-resource="selectedResource"
                :selected-hole="selectedHole"
                :resource-links="resourceLinks"
                @resource="selectResource"
                @hole="selectedHole = $event"
                ><template #controls
                  ><div class="wc-sim-controls">
                    <button
                      class="wc-primary"
                      @click="toggleSimulation"
                      :disabled="busy || dirty || state.phase === 'fault'"
                    >
                      {{
                        state.phase === "running" && autoAdvance
                          ? wording("暂停仿真", "Pause simulation")
                          : wording("播放仿真", "Play simulation")
                      }}
                    </button>
                    <button
                      v-if="state.phase === 'running' && !autoAdvance"
                      @click="perform('pause')"
                      :disabled="busy"
                    >
                      {{ wording("暂停仿真", "Pause simulation") }}
                    </button>
                    <button
                      @click="stepSimulation"
                      :disabled="busy || state.phase !== 'running'"
                    >
                      {{ wt("next") }}
                    </button>
                    <button
                      v-if="['paused', 'completed'].includes(state.phase)"
                      @click="perform('reset')"
                      :disabled="busy"
                    >
                      {{ wt("reset") }}
                    </button>
                  </div></template
                ></WorkstationTwin
              >
            </section>
            <section class="wc-parameter-panel">
              <header>
                <div>
                  <h2>{{ wt("process") }}</h2>
                </div>
              </header>
              <div class="wc-param-tabs" :aria-label="wt('process')">
                <button
                  v-for="group in ['drilling', 'countersinking', 'riveting']"
                  :key="group"
                  :class="{ active: parameterGroup === group }"
                  @click="parameterGroup = group"
                >
                  {{ wt(group) }}
                </button>
              </div>
              <form @submit.prevent="saveRecipe">
                <p
                  v-if="parameterGroup === 'riveting'"
                  class="wc-data-preparation"
                >
                  {{
                    wording(
                      "分段时间、流量、力矩和顶紧力在下方完整程序表中设置。",
                      "Set segment durations, flow, torque and backing force in the complete program below.",
                    )
                  }}
                </p>
                <div class="wc-parameter-fields">
                  <div
                    v-for="p in visibleParameters"
                    :key="p.key"
                    class="wc-field"
                  >
                    <label :for="`wc-${p.key}`">{{ localized(p.label) }}</label>
                    <div class="wc-number-input">
                      <input
                        :id="`wc-${p.key}`"
                        v-model.number="draft[p.key]"
                        type="number"
                        :min="p.min"
                        :max="p.max"
                        :step="p.step"
                        :disabled="
                          busy ||
                          ['running', 'paused', 'fault'].includes(state.phase)
                        "
                        :aria-invalid="!validValue(p)"
                        :aria-describedby="`hint-${p.key}`"
                        required
                      /><span>{{
                        p.unit || wording("未注明单位", "Unit not specified")
                      }}</span>
                    </div>
                    <small
                      v-if="!validValue(p)"
                      :id="`hint-${p.key}`"
                      :class="{ invalid: !validValue(p) }"
                      >{{ wt("constraints") }} {{ p.min }}–{{ p.max }}
                      {{ p.unit }}</small
                    >
                  </div>
                </div>
                <div class="wc-param-actions">
                  <span v-if="dirty" class="wc-unsaved">{{
                    wt("modified")
                  }}</span
                  ><button
                    v-if="dirty"
                    type="button"
                    @click="discard"
                    :disabled="busy"
                  >
                    {{ wt("discard") }}</button
                  ><button
                    type="submit"
                    class="wc-primary"
                    :disabled="
                      !dirty ||
                      !allValid ||
                      busy ||
                      ['running', 'paused', 'fault'].includes(state.phase)
                    "
                  >
                    {{ busy ? wt("thinking") : wt("save") }}
                  </button>
                </div>
              </form>
            </section>
          </div>
          <WorkstationTelemetry
            :snapshot="data"
            @context="measurementContext = $event"
          />
          <WorkstationProgram
            v-if="parameterGroup === 'riveting'"
            :segments="draftSegments"
            :disabled="
              busy || ['running', 'paused', 'fault'].includes(state.phase)
            "
            @update="updateProgram"
          />
          <section class="wc-cycle">
            <header>
              <div>
                <h2>{{ wt("cycle") }}</h2>
                <span class="wc-state-pill" :class="state.phase">{{
                  wt(state.phase)
                }}</span>
              </div>
            </header>
            <ol class="wc-sequence">
              <li
                v-for="(step, index) in visibleSteps"
                :key="step.key"
                :class="{
                  current: state.step === step.index,
                  complete: isStepComplete(step.index),
                }"
              >
                <span>{{ index + 1 }}</span>
                <div>
                  <strong>{{ localized(step.label) }}</strong
                  ><small>{{
                    step.resource === "fixture"
                      ? wording("测量系统", "Metrology")
                      : step.resource === "r1"
                        ? state.roles.tool_robot.toUpperCase()
                        : state.roles.backing_robot.toUpperCase()
                  }}</small>
                </div>
              </li>
            </ol>
            <div class="wc-progress-row">
              <div>
                <strong>{{ wt("progress") }}</strong
                ><span
                  >{{ state.completed_holes }} / {{ state.total_holes }}</span
                >
              </div>
              <div class="wc-hole-list">
                <button
                  v-for="n in state.total_holes"
                  :key="n"
                  :class="{
                    complete: n <= state.completed_holes,
                    current: n === state.selected_hole,
                    selected: n === selectedHole,
                  }"
                  :aria-label="`${wt('hole')} ${n}: ${holeState(n)}`"
                  @click="selectedHole = n"
                >
                  {{ String(n).padStart(2, "0") }}
                </button>
              </div>
              <small
                >{{ wt("hole") }} {{ selectedHole }} ·
                {{ holeState(selectedHole) }}</small
              >
            </div>
          </section>
          <div class="wc-lower-grid">
            <section class="wc-conditions">
              <h2>{{ wt("interlocks") }}</h2>
              <ul>
                <li v-for="(value, key) in state.interlocks" :key="key">
                  <span class="wc-condition-icon" :class="{ failed: !value }">{{
                    value ? "✓" : "!"
                  }}</span
                  >{{ wt(String(key))
                  }}<small>{{ wt(value ? "met" : "notMet") }}</small>
                </li>
              </ul>
            </section>
            <section class="wc-anomalies">
              <h2>{{ wt("anomalies") }}</h2>
              <p>
                {{
                  wording(
                    "验证条件阻断、异常追溯和人工复核。",
                    "Verify condition blocking, evidence and operator review.",
                  )
                }}
              </p>
              <div>
                <button
                  v-for="f in ['guard_open', 'low_pressure', 'tool_worn']"
                  :key="f"
                  @click="perform('fault', { fault: f })"
                  :disabled="busy || state.phase === 'fault'"
                >
                  {{ wt(f) }}
                </button>
              </div>
            </section>
          </div>
        </template>
        <section v-else-if="activeTab === 'scenarios'" class="wc-content-page">
          <header>
            <h2>{{ wt("scenarios") }}</h2>
            <p>{{ wt("scenarioHint") }}</p>
          </header>
          <form class="wc-binding-form" @submit.prevent="bindScenario">
            <label
              >{{ wt("scenario")
              }}<select v-model="scenario">
                <option
                  v-for="s in ['panel_drilling_riveting', 'panel_inspection']"
                  :key="s"
                  :value="s"
                >
                  {{ wt(s) }}
                </option>
              </select></label
            >
            <div class="wc-binding-grid">
              <label v-for="role in roleNames" :key="role.key"
                >{{ wt(role.label)
                }}<select v-model="roles[role.key]">
                  <option v-for="r in resources" :key="r.id" :value="r.id">
                    {{ r.code }} · {{ wt(r.label) }}
                  </option></select
                ><small>{{
                  wording(
                    "按能力检查绑定有效性",
                    "Binding is checked against capabilities",
                  )
                }}</small></label
              >
            </div>
            <button
              class="wc-primary"
              :disabled="busy || !['ready', 'completed'].includes(state.phase)"
            >
              {{ wt("bind") }}
            </button>
          </form>
          <h2>
            {{ wt("skillLibrary") }}
            <span class="wc-count">{{ data.skills.length }}</span>
          </h2>
          <p>{{ wt("skillNote") }}</p>
          <div class="wc-skill-grid">
            <article v-for="skill in data.skills" :key="skill.key">
              <div>
                <span>{{
                  skill.role === "fixture" ? "F1" : skill.role.toUpperCase()
                }}</span
                ><small>{{ wt("preprogrammed") }}</small>
              </div>
              <h3>{{ localized(skill.label) }}</h3>
              <code>{{ skill.key }}</code>
              <p>
                {{ wt("capability") }}: {{ capabilityLabel(skill.capability) }}
              </p>
            </article>
          </div>
        </section>
        <WorkstationTelemetry
          v-else-if="activeTab === 'telemetry'"
          :snapshot="data"
          full
          @context="measurementContext = $event"
        />
        <WorkstationMes v-else-if="activeTab === 'mes'" />
        <WorkstationData v-else-if="activeTab === 'data'" :snapshot="data" />
        <section v-else-if="activeTab === 'evidence'" class="wc-content-page">
          <header class="wc-content-toolbar">
            <div>
              <h2>{{ wt("evidence") }}</h2>
              <p>{{ wt("trace") }}</p>
            </div>
            <button @click="exportEvents" :disabled="!state.events.length">
              {{ wt("export") }}
            </button>
          </header>
          <p v-if="!state.events.length" class="wc-empty">
            {{ wt("eventsEmpty") }}
          </p>
          <div v-else class="wc-event-list">
            <article
              v-for="event in [...state.events].reverse()"
              :key="event.id"
            >
              <span class="wc-event-marker"></span>
              <div>
                <header>
                  <strong>{{ actionLabel(event.action) }}</strong
                  ><span>R{{ event.revision }}</span
                  ><time>{{ time(event.timestamp) }}</time>
                </header>
                <p v-if="event.details.stage">
                  {{
                    localized(
                      data.steps.find((s: any) => s.key === event.details.stage)
                        ?.label,
                    )
                  }}
                  · {{ wt("hole") }} {{ event.details.hole }} ·
                  {{ wt("simulated") }}
                </p>
                <p v-if="event.details.fault">{{ wt(event.details.fault) }}</p>
                <p v-if="event.action === 'recipe'">
                  <span v-for="(value, key) in event.details" :key="key"
                    >{{ localized(parameterByKey(String(key))?.label) }}:
                    {{ (value as any).before }} → {{ (value as any).after }}
                    {{ parameterByKey(String(key))?.unit }}<br
                  /></span>
                </p>
                <p v-if="event.details.scenario">
                  {{ wt(event.details.scenario) }}
                </p>
                <p v-if="event.configuration">
                  {{ event.configuration.profile_key }} ·
                  {{ event.configuration.condition_key }}
                </p>
                <p v-if="event.action === 'profile'">
                  {{ event.details.profile_key }} ·
                  {{ event.details.condition_key }}
                </p>
                <p v-if="event.program_change">
                  {{
                    wording(
                      "分段铆接程序已更新",
                      "Segmented riveting program updated",
                    )
                  }}
                </p>
                <small>{{ event.id }}</small>
              </div>
            </article>
          </div>
        </section>
        <section v-else class="wc-content-page">
          <header>
            <h2>{{ wt("aas") }}</h2>
            <p>{{ wt("modelNote") }}</p>
          </header>
          <div class="wc-model-resources">
            <article
              v-for="r in [
                { id: 'cell', code: 'DR-01', label: 'title' },
                ...resources,
              ]"
              :key="r.id"
            >
              <span class="wc-resource-id">{{ r.code }}</span>
              <div>
                <h3>{{ wt(r.label) }}</h3>
                <p>
                  {{
                    r.id === "cell"
                      ? data.aas_id
                      : `urn:a4s:drilling-riveting:asset:${r.id}:01`
                  }}
                </p>
              </div>
              <span class="wc-chip">Instance</span>
            </article>
          </div>
          <p class="wc-model-note">{{ wt("identityNote") }}</p>
          <div class="wc-model-table">
            <div v-for="model in models" :key="model.name">
              <strong
                ><a v-if="model.name === 'CapabilityDescription' && capabilityModelUrl" :href="capabilityModelUrl" target="_blank" rel="noopener noreferrer">{{ model.name }} ↗</a><template v-else>{{ model.name }}</template><small>{{ model.version }}</small></strong
              ><span :class="{ custom: !model.standard }">{{
                model.name === 'CapabilityDescription' ? wording('IDTA 应用剖面', 'IDTA profile') : wt(model.standard ? "standard" : "custom")
              }}</span>
              <p>{{ localized(model.purpose) }}</p>
            </div>
          </div>
          <a
            v-if="safeAasUiUrl"
            :href="safeAasUiUrl"
            target="_blank"
            rel="noopener noreferrer"
            class="wc-external-link"
            >{{ wt("viewAas") }} ↗</a
          >
        </section>
        <footer class="wc-page-footer">
          <span>AAS · DR-01</span>
        </footer>
      </template>
    </main>
    <div
      class="wc-divider"
      role="separator"
      tabindex="0"
      aria-orientation="vertical"
      :aria-label="
        wording(
          '调整工作台和助手宽度；左右方向键调整，Home 恢复',
          'Resize workspace and assistant; arrow keys adjust, Home resets',
        )
      "
      :aria-valuenow="split.value.value"
      :aria-valuemin="split.minimum.value"
      :aria-valuemax="split.maximum.value"
      @pointerdown="split.down"
      @pointermove="split.move"
      @pointerup="split.end"
      @pointercancel="split.cancel"
      @keydown="split.key"
      @dblclick="split.reset"
    >
      <span aria-hidden="true"></span>
      <div class="wc-divider-actions">
        <button
          @pointerdown.stop
          @click.stop="split.adjust(-50)"
          :aria-label="wording('加宽助手', 'Widen assistant')"
        >
          ‹</button
        ><button
          @pointerdown.stop
          @click.stop="split.adjust(50)"
          :aria-label="wording('加宽工作台', 'Widen workspace')"
        >
          ›
        </button>
      </div>
    </div>
    <WorkstationChat
      :measurement-context="{
        ...measurementContext,
        execution_id: state?.execution_id,
      }"
      @complete="refresh"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
import WorkstationTwin from "./WorkstationTwin.vue";
import WorkstationChat from "./WorkstationChat.vue";
import WorkstationProfiles from "./WorkstationProfiles.vue";
import WorkstationProgram from "./WorkstationProgram.vue";
import WorkstationData from "./WorkstationData.vue";
import WorkstationTelemetry from "./WorkstationTelemetry.vue";
import WorkstationMes from "./WorkstationMes.vue";
import "./workstation-dashboard.css";
import { api } from "../services/api";
import {
  wt,
  wording,
  localized,
  workcellLanguage,
  actionLabel,
  workcellError,
} from "../services/workstationLocale";
import { useEnvStore } from "../stores/environmentStore";
import "./workstation.css";
import "./workstation-extension.css";
import "./workstation-compact.css";
import { useWorkstationSplit } from "../services/useWorkstationSplit";
const layout = ref<HTMLElement | null>(null);
const split = useWorkstationSplit(layout);
const env = useEnvStore();
const measurementContext = ref<any>({
  mode: "recorded",
  asset: "cell",
  execution_id: "",
});
const previousTitle = document.title;
function updateTitle() {
  document.title = "A4S | " + wt("title");
}
watch(workcellLanguage, updateTitle);
const data = ref<any>(null),
  error = ref(""),
  notice = ref(""),
  busy = ref(false),
  activeTab = ref("overview"),
  parameterGroup = ref("drilling");
const selectedResource = ref("r1"),
  selectedHole = ref(1),
  autoAdvance = ref(false);
const draft = ref<Record<string, number | string>>({}),
  scenario = ref("panel_drilling_riveting"),
  roles = ref<Record<string, string>>({
    tool_robot: "r1",
    backing_robot: "r2",
    inspection: "fixture",
  });
const state = computed(() => data.value?.state);
const resourceLinks = computed(() =>
  Object.fromEntries(
    Object.entries(data.value?.resource_ids || {}).map(([key, id]) => {
      try {
        const url = new URL(env.aasUiUrl);
        const repository = new URL(env.aasServerUrl);
        if (
          ![url, repository].every((u) =>
            ["http:", "https:"].includes(u.protocol),
          )
        )
          return [key, ""];
        url.search = "";
        url.hash = "";
        const encoded = btoa(
          String.fromCharCode(...new TextEncoder().encode(String(id))),
        )
          .replace(/\+/g, "-")
          .replace(/\//g, "_")
          .replace(/=+$/, "");
        url.searchParams.set(
          "aas",
          `${repository.toString().replace(/\/$/, "")}/shells/${encoded}`,
        );
        return [key, url.toString()];
      } catch {
        return [key, ""];
      }
    }),
  ),
);
const tabs = [
  "overview",
  "telemetry",
  "mes",
  "scenarios",
  "data",
  "evidence",
  "aas",
];
const draftSegments = ref<Record<string, any>>({});
const resources = [
  { id: "r1", code: "R1", label: "toolRobot" },
  { id: "r2", code: "R2", label: "backingRobot" },
  { id: "fixture", code: "F1", label: "fixture" },
];
const roleNames = [
  { key: "tool_robot", label: "toolRobot" },
  { key: "backing_robot", label: "backingRobot" },
  { key: "inspection", label: "fixture" },
];
const capabilityNames: Record<string, [string, string]> = {
  positioning: ["定位", "Positioning"],
  hole_making: ["制孔", "Hole making"],
  countersinking: ["锪窝", "Countersinking"],
  fastening: ["紧固连接", "Fastening"],
  tool_verification: ["刀具核验", "Tool verification"],
  retraction: ["退刀", "Retraction"],
  support: ["顶紧支撑", "Backing support"],
  cooperative_motion: ["协同运动", "Cooperative motion"],
  fastening_support: ["铆接支撑", "Fastening support"],
  release: ["松开", "Release"],
  parking: ["待机归位", "Parking"],
  inspection: ["质量检测", "Inspection"],
  fixture_verification: ["工装核验", "Fixture verification"],
};
function capabilityLabel(key: string) {
  const v = capabilityNames[key];
  return v ? wording(v[0], v[1]) : key;
}
const models = [
  {
    name: "CapabilityDescription",
    version: "IDTA 02020 · v1.0.2",
    standard: true,
    purpose: {
      zh: "资源可提供能力、场景所需能力，以及到技能 Operation 的实现关系",
      en: "Offered resource capabilities, scenario requirements and realizing skill Operations",
    },
  },
  {
    name: "ProcessConfigurationCatalog",
    version: "A4S · v1.0",
    standard: false,
    purpose: {
      zh: "9份PCD、43项工况、分段程序、版本与来源疑点",
      en: "9 PCDs, 43 stack conditions, segment programs, revisions and source discrepancies",
    },
  },
  {
    name: "MultimodalDataInterfaces",
    version: "A4S · v1.0",
    standard: false,
    purpose: {
      zh: "7类多模态数据契约、格式及接入接口状态",
      en: "Seven multimodal contracts, file formats and adapter availability",
    },
  },
  {
    name: "Digital Nameplate",
    version: "IDTA 02006 · v3.0",
    standard: true,
    purpose: {
      zh: "工作站、机器人和辅助工装身份",
      en: "Identity of the cell, robots and fixture",
    },
  },
  {
    name: "Technical Data",
    version: "IDTA 02003 · v2.0",
    standard: true,
    purpose: {
      zh: "资源通用技术信息",
      en: "General resource technical information",
    },
  },
  {
    name: "DrillingRivetingProcess",
    version: "A4S · v1.0",
    standard: false,
    purpose: {
      zh: "工艺参数、单位、参考值与来源",
      en: "Process parameters, units, reference values and provenance",
    },
  },
  {
    name: "WorkcellExecution",
    version: "A4S · v1.0",
    standard: false,
    purpose: {
      zh: "配方、仿真运行值、执行条件和事件证据",
      en: "Recipe, simulation telemetry, conditions and evidence",
    },
  },
  {
    name: "RobotSkillServices",
    version: "A4S · v1.0",
    standard: false,
    purpose: {
      zh: "能力、技能契约与服务调用",
      en: "Capabilities, skill contracts and service invocation",
    },
  },
  {
    name: "CooperativeScenario",
    version: "A4S · v1.0",
    standard: false,
    purpose: {
      zh: "场景目标、角色、能力与任务规则",
      en: "Scenario goals, roles, capabilities and task rules",
    },
  },
];
const capabilityModelUrl = computed(() => {
  if (!data.value?.capability_ids?.cell) return null;
  try {
    const url = new URL(env.aasUiUrl), base = new URL(env.aasServerUrl);
    if (![url, base].every(u => ['http:', 'https:'].includes(u.protocol))) return null;
    const encoded = (id: string) => btoa(String.fromCharCode(...new TextEncoder().encode(id))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    const repository = base.toString().replace(/\/$/, '');
    url.search = ''; url.hash = '';
    url.searchParams.set('aas', repository + '/shells/' + encoded(data.value.aas_id));
    url.searchParams.set('path', repository + '/submodels/' + encoded(data.value.capability_ids.cell));
    return url.toString();
  } catch { return null; }
});
const safeAasUiUrl = computed(() => {
  try {
    const u = new URL(env.aasUiUrl);
    return ["http:", "https:"].includes(u.protocol) ? u.toString() : null;
  } catch {
    return null;
  }
});
const dirty = computed(
  () =>
    !!state.value &&
    (Object.keys(draft.value).some(
      (k) => draft.value[k] !== state.value.parameters[k],
    ) ||
      JSON.stringify(draftSegments.value) !==
        JSON.stringify(state.value.rivet_segments || {})),
);
const visibleParameters = computed(
  () =>
    data.value?.specification.parameters.filter(
      (p: any) =>
        p.group === parameterGroup.value &&
        !["rivet_time", "rivet_torque", "bucking_force"].includes(p.key),
    ) || [],
);
const allValid = computed(
  () =>
    data.value?.specification.parameters.every(validValue) &&
    programValid.value,
);
const programValid = computed(() =>
  Object.values(draftSegments.value).every(
    (s: any) =>
      [
        "duration_ms",
        "flow_channels",
        "seating_torque_pct",
        "bucking_force_daN",
      ].every(
        (field) =>
          typeof s[field] === "number" &&
          Number.isFinite(s[field]) &&
          s[field] >= 0 &&
          s[field] <=
            (field === "duration_ms"
              ? 5000
              : field === "flow_channels"
                ? 2
                : 100),
      ) &&
      [0, 1, 2].includes(s.flow_channels) &&
      (s.kind !== "wait" || s.flow_channels === 0),
  ),
);
const visibleSteps = computed(
  () =>
    data.value?.steps
      .map((s: any, index: number) => ({ ...s, index }))
      .filter((s: any) => data.value.active_steps?.includes(s.index)) || [],
);
let disposed = false,
  timer: ReturnType<typeof setTimeout> | undefined,
  pollBusy = false;
function validValue(p: any) {
  const v = draft.value[p.key];
  return (
    typeof v === "number" && Number.isFinite(v) && v >= p.min && v <= p.max
  );
}
function format(value: number) {
  return new Intl.NumberFormat(
    workcellLanguage.value === "zh" ? "zh-CN" : "en-GB",
    { maximumFractionDigits: 3 },
  ).format(value);
}
function time(value: string) {
  return new Intl.DateTimeFormat(
    workcellLanguage.value === "zh" ? "zh-CN" : "en-GB",
    {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      timeZone: "Europe/Berlin",
    },
  ).format(new Date(value));
}
function parameterByKey(key: string) {
  return data.value.specification.parameters.find((p: any) => p.key === key);
}
function holeState(n: number) {
  return wt(
    n <= state.value.completed_holes
      ? "done"
      : n === state.value.selected_hole
        ? "current"
        : "pending",
  );
}
function isStepComplete(index: number) {
  return state.value.phase === "completed" || state.value.step > index;
}
function discard() {
  draft.value = { ...state.value.parameters };
  draftSegments.value = JSON.parse(
    JSON.stringify(state.value.rivet_segments || {}),
  );
}
function updateProgram(value: Record<string, any>) {
  draftSegments.value = value;
  const first = Object.values(value).find((row: any) => row.order === 1);
  if (first) {
    draft.value.rivet_time = first.duration_ms;
    draft.value.rivet_torque = first.seating_torque_pct;
    draft.value.bucking_force = first.bucking_force_daN;
  }
}
function selectResource(id: string) {
  selectedResource.value = id;
}
function accept(result: any) {
  const keep = dirty.value;
  if (disposed) return;
  if (data.value && result.state.revision < data.value.state.revision) return;
  data.value = result;
  if (!keep) discard();
}
async function refresh() {
  if (busy.value || pollBusy || disposed) return;
  pollBusy = true;
  try {
    const r = await api.get("/api/workstation");
    accept(r.data);
    error.value = "";
  } catch (e: any) {
    error.value = e.message;
    autoAdvance.value = false;
  } finally {
    pollBusy = false;
  }
}
async function perform(action: string, payload: Record<string, any> = {}) {
  if (busy.value || !state.value || disposed) return;
  busy.value = true;
  notice.value = "";
  error.value = "";
  try {
    const { data: result } = await api.post<any>(
      `/api/workstation/actions/${action}`,
      { expected_revision: state.value.revision, ...payload },
    );
    if (disposed) return;
    data.value = {
      ...data.value,
      state: result.state,
      observed_at: new Date().toISOString(),
    };
    if (action === "recipe" || action === "profile") {
      discard();
      notice.value = action === "recipe" ? "saved" : "profileApplied";
    }
    if (action === "scenario") notice.value = "bound";
    if (result.recording_warning) error.value = result.recording_warning;
    if (state.value.phase !== "running") autoAdvance.value = false;
  } catch (e: any) {
    error.value = e.message;
    autoAdvance.value = false;
  } finally {
    busy.value = false;
  }
}
async function saveRecipe() {
  if (allValid.value)
    await perform("recipe", {
      parameters: draft.value,
      rivet_segments: draftSegments.value,
    });
}
async function toggleSimulation() {
  if (busy.value || dirty.value || error.value) return;
  if (state.value.phase === "running" && autoAdvance.value) {
    await perform("pause");
    return;
  }
  if (state.value.phase === "completed") await perform("reset");
  if (error.value) return;
  if (["ready", "paused"].includes(state.value.phase)) await perform("start");
  if (!error.value && state.value.phase === "running") autoAdvance.value = true;
}
async function stepSimulation() {
  autoAdvance.value = false;
  await perform("advance");
}
async function applyProfile(payload: any) {
  autoAdvance.value = false;
  await perform("profile", payload);
  if (!error.value) await refresh();
}
async function bindScenario() {
  await perform("scenario", { scenario: scenario.value, roles: roles.value });
  if (!error.value) await refresh();
}
function exportEvents() {
  const blob = new Blob(
    [
      JSON.stringify(
        {
          aas_id: data.value.aas_id,
          mode: "simulation",
          events: state.value.events,
        },
        null,
        2,
      ),
    ],
    { type: "application/json" },
  );
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "DR-01-execution-records.json";
  a.click();
  URL.revokeObjectURL(url);
}
async function tick() {
  if (disposed) return;
  if (document.visibilityState === "visible") {
    if (autoAdvance.value && state.value?.phase === "running" && !error.value)
      await perform("advance");
    else await refresh();
  }
  if (!disposed) timer = setTimeout(tick, 2500);
}
onMounted(async () => {
  updateTitle();
  await refresh();
  if (state.value) {
    scenario.value = state.value.scenario;
    roles.value = { ...state.value.roles };
  }
  if (!disposed) timer = setTimeout(tick, 2500);
});
onUnmounted(() => {
  disposed = true;
  document.title = previousTitle;
  if (timer) clearTimeout(timer);
});
</script>
