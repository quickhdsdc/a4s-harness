<template>
  <section
    class="wc-profile-panel"
    :aria-label="wording('PCD 工艺配置', 'PCD process configuration')"
  >
    <header class="wc-profile-heading">
      <h2>{{ wording("PCD 工艺配置", "PCD process configuration") }}</h2>
      <div class="wc-profile-links">
        <a
          v-if="selected"
          :href="documentUrl"
          target="_blank"
          rel="noopener noreferrer"
          >{{ wording("查看原始 PCD", "View source PCD") }} ↗</a
        >
        <a
          v-if="aasUrl"
          :href="aasUrl"
          target="_blank"
          rel="noopener noreferrer"
          >{{ wording("查看 AAS SM", "View AAS SM") }} ↗</a
        >
      </div>
    </header>
    <form
      class="wc-profile-form"
      @submit.prevent="requestApply"
    >
      <label
        >{{ wording("工艺文件与版本", "Process document & revision")
        }}<select v-model="profileKey" :disabled="busy">
          <option
            v-for="profile in profiles"
            :key="profile.key"
            :value="profile.key"
          >
            RI-{{ profile.document.split("RI-").pop() }} ·
            {{ profile.entry_material }} / {{ profile.exit_material }}
          </option>
        </select></label
      >
      <label
        >{{ wording("材料叠层工况", "Material stack condition")
        }}<select v-model="conditionKey" :disabled="busy">
          <option
            v-for="(condition, key) in selected?.conditions"
            :key="key"
            :value="key"
          >
            {{ wording("工况", "Case") }} {{ condition.index }} ·
            {{ condition.entry_thickness_mm }} +
            {{ condition.exit_thickness_mm }} mm →
            {{ condition.stated_total_mm }} mm
          </option>
        </select></label
      >
      <button
        class="wc-primary"
        :disabled="busy || phase === 'fault' || !selected || !conditionKey"
        :title="phase === 'fault' ? wording('请先复核并恢复异常', 'Review and recover the fault first') : undefined"
      >
        {{ wording("应用工艺配置", "Apply process configuration") }}
      </button>
    </form>
    <dialog ref="confirmation" class="wc-profile-confirm" aria-labelledby="wc-profile-confirm-title" aria-describedby="wc-profile-confirm-description">
      <form @submit.prevent="apply">
        <h3 id="wc-profile-confirm-title">{{ wording('应用工艺配置', 'Apply process configuration') }}</h3>
        <p id="wc-profile-confirm-description">
          {{ ['running', 'paused'].includes(phase)
            ? wording('将结束当前仿真并应用所选工艺配置，已执行记录保留。', 'End the current simulation and apply the selected configuration. Execution records are retained.')
            : wording('将用所选工艺配置替换未保存的参数。', 'Replace unsaved parameters with the selected process configuration.') }}
          {{ dirty && ['running', 'paused'].includes(phase) ? wording('未保存的参数将被替换。', 'Unsaved parameters will be replaced.') : '' }}
        </p>
        <div class="wc-profile-confirm-actions">
          <button type="button" @click="confirmation?.close()">{{ wording('取消', 'Cancel') }}</button>
          <button class="wc-primary" :disabled="busy || phase === 'fault'">{{ wording('应用工艺配置', 'Apply process configuration') }}</button>
        </div>
      </form>
    </dialog>
  </section>
</template>
<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { wording } from "../services/workstationLocale";
import { useEnvStore } from "../stores/environmentStore";
const props = defineProps<{
  profiles: any[];
  aasId: string;
  submodelId: string;
  activeKey: string;
  activeCondition: string;
  busy: boolean;
  phase: string;
  dirty: boolean;
}>();
const emit = defineEmits(["apply"]);
const env = useEnvStore(),
  confirmation = ref<HTMLDialogElement>(),
  profileKey = ref(props.activeKey),
  conditionKey = ref(props.activeCondition);
const selected = computed(() =>
  props.profiles.find((p) => p.key === profileKey.value),
);
function requestApply() {
  if (props.busy || props.phase === 'fault' || !selected.value || !conditionKey.value) return;
  if (props.dirty || ['running', 'paused'].includes(props.phase)) confirmation.value?.showModal();
  else apply();
}
function apply() {
  if (props.busy || props.phase === 'fault') return;
  confirmation.value?.close();
  emit('apply', {
    profile_key: profileKey.value,
    condition_key: conditionKey.value,
    restart_cycle: ['running', 'paused'].includes(props.phase),
  });
}
const documentUrl = computed(
  () =>
    `${env.backendUrl}/api/workstation/profiles/${encodeURIComponent(profileKey.value)}/document`,
);
function encodedId(value: string) {
  return btoa(String.fromCharCode(...new TextEncoder().encode(value)))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}
const aasUrl = computed(() => {
  if (!selected.value || !props.aasId || !props.submodelId) return "";
  try {
    const viewer = new URL(env.aasUiUrl);
    const repository = new URL(env.aasServerUrl);
    if (
      ![viewer, repository].every((url) =>
        ["http:", "https:"].includes(url.protocol),
      )
    )
      return "";
    const base = repository.toString().replace(/\/$/, "");
    viewer.search = "";
    viewer.hash = "";
    viewer.searchParams.set("aas", `${base}/shells/${encodedId(props.aasId)}`);
    viewer.searchParams.set(
      "path",
      `${base}/submodels/${encodedId(props.submodelId)}/submodel-elements/${selected.value.aas_path || 'profiles.' + selected.value.key}`,
    );
    return viewer.toString();
  } catch {
    return "";
  }
});
watch(profileKey, () => {
  conditionKey.value =
    profileKey.value === props.activeKey
      ? props.activeCondition
      : Object.keys(selected.value?.conditions || {})[0];
});
watch(
  () => [props.activeKey, props.activeCondition],
  () => {
    profileKey.value = props.activeKey;
    conditionKey.value = props.activeCondition;
  },
  { flush: "sync" },
);
</script>
