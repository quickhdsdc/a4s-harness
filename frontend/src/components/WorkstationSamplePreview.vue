<template>
  <section class="ws-sample-preview">
    <header class="ws-section-heading">
      <h3>{{ data?.filename || wording("样本分析", "Sample analysis") }}</h3>
      <button @click="$emit('close')">{{ wording("关闭", "Close") }}</button>
    </header>
    <p v-if="error" class="wc-error" role="alert">{{ error }}</p>
    <p v-else-if="!data">{{ wording("加载中…", "Loading…") }}</p>
    <template v-else>
      <div class="ws-signal-context">
        <span>{{ data.metadata.asset.toUpperCase() }}</span
        ><span>{{ data.metadata.profile_key }}</span
        ><span>{{ data.metadata.capture_time || "—" }}</span
        ><span>{{ data.metadata.data_origin }}</span>
      </div>
      <img v-if="data.kind === 'image'" :src="url" :alt="data.filename" />
      <video
        v-if="data.kind === 'video'"
        :src="url"
        controls
        preload="metadata"
      />
      <audio
        v-if="data.kind === 'audio'"
        :src="url"
        controls
        preload="metadata"
      />
      <select
        v-if="current?.spectrum?.length"
        v-model="domain"
        :aria-label="wording('分析视图', 'Analysis view')"
      >
        <option value="time">{{ wording("波形", "Waveform") }}</option>
        <option value="frequency">{{ wording("频谱", "Spectrum") }}</option>
      </select>
      <template v-if="data.series?.length"
        ><select
          v-model="selected"
          :aria-label="wording('数据通道', 'Data channel')"
        >
          <option v-for="s in data.series" :key="s.key" :value="s.key">
            {{ s.key }} {{ s.unit }}
          </option></select
        ><WorkstationSignalPlot
          :points="
            domain === 'frequency'
              ? current?.spectrum || []
              : current?.points || []
          "
          :unit="current?.unit"
          :label="selected"
          :x-unit="
            domain === 'frequency' ? 'Hz' : current?.x_unit || data.x_unit
          "
        /><span
          >{{ current?.samples }} {{ wording("个样本", "samples") }}</span
        ></template
      >
      <div v-if="data.rows?.length" class="wc-data-table-scroll">
        <table class="wc-data-table">
          <thead>
            <tr>
              <th v-for="column in data.columns" :key="column">{{ column }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, i) in data.rows" :key="i">
              <td v-for="column in data.columns" :key="column">
                {{ row[column] }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>
<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { api } from "../services/api";
import { useEnvStore } from "../stores/environmentStore";
import { wording } from "../services/workstationLocale";
import WorkstationSignalPlot from "./WorkstationSignalPlot.vue";
const props = defineProps<{ identifier: string }>();
const domain = ref("time");
defineEmits(["close"]);
const env = useEnvStore(),
  data = ref<any>(null),
  error = ref(""),
  selected = ref("");
const url = computed(
  () =>
    `${env.backendUrl}/api/workstation/data/samples/${encodeURIComponent(props.identifier)}/content`,
);
const current = computed(() =>
  data.value?.series.find((s: any) => s.key === selected.value),
);
let generation = 0;
watch(
  () => props.identifier,
  async (id) => {
    domain.value = "time";
    const request = ++generation;
    data.value = null;
    error.value = "";
    try {
      const result = await api.get<any>(
        `/api/workstation/data/samples/${encodeURIComponent(id)}/preview`,
        { timeout: 60000 },
      );
      if (request === generation) {
        data.value = result.data;
        selected.value = data.value.series[0]?.key || "";
      }
    } catch (e: any) {
      if (request === generation) error.value = e.message;
    }
  },
  { immediate: true },
);
</script>
