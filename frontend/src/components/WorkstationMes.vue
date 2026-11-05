<template>
  <section class="ws-mes wc-content-page">
    <header class="ws-section-heading">
      <h2>OpenMES</h2>
      <div class="ws-controls">
        <a
          v-if="data"
          :href="data.endpoint"
          target="_blank"
          rel="noopener noreferrer"
          >{{ wording("打开 OpenMES", "Open OpenMES") }} ↗</a
        ><button @click="load" :disabled="busy">
          {{ wording("刷新", "Refresh") }}</button
        ><button :aria-pressed="paused" @click="paused = !paused">
          {{
            paused
              ? wording("继续刷新", "Resume updates")
              : wording("暂停刷新", "Pause updates")
          }}
        </button>
      </div>
    </header>
    <p v-if="error" class="wc-error" role="alert">
      {{ wording("OpenMES 暂不可用", "OpenMES unavailable") }}
    </p>
    <p v-if="!data && !error">{{ wording("加载中…", "Loading…") }}</p>
    <template v-if="data">
      <div class="ws-mes-counts">
        <span
          >{{ wording("工作单", "Work orders") }}
          <strong>{{ data.orders.length }}</strong></span
        ><span
          >{{ wording("产线", "Lines") }}
          <strong>{{ data.lines.length }}</strong></span
        ><span
          >{{ wording("登记设备", "Registered equipment") }}
          <strong>{{ data.workstations.length }}</strong></span
        ><time>{{ new Date(data.observed_at).toLocaleString() }}</time>
      </div>
      <label class="ws-mes-filter"
        >{{ wording("产线", "Line")
        }}<select v-model="lineId">
          <option value="">{{ wording("全部产线", "All lines") }}</option>
          <option
            v-for="line in data.lines"
            :key="line.id"
            :value="String(line.id)"
          >
            {{ line.name }}
          </option>
        </select></label
      >
      <h3>{{ wording("工作单", "Work orders") }}</h3>
      <div v-if="orders.length" class="wc-data-table-scroll">
        <table class="wc-data-table">
          <thead>
            <tr>
              <th>{{ wording("工作单 / 产品", "Order / product") }}</th>
              <th>{{ wording("产线", "Line") }}</th>
              <th>{{ wording("状态", "Status") }}</th>
              <th>{{ wording("已完成 / 计划", "Produced / planned") }}</th>
              <th>{{ wording("计划时间", "Planned slot") }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="order in orders" :key="order.id">
              <td>
                {{ order.order_no
                }}<small>{{ order.product_type?.name }}</small>
              </td>
              <td>{{ line(order.line_id) }}</td>
              <td>{{ order.status }}</td>
              <td>
                {{ order.produced_qty ?? "—" }} / {{ order.planned_qty ?? "—" }}
              </td>
              <td>
                {{ date(order.planned_start_at)
                }}<small>{{ date(order.planned_end_at) }}</small>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="ws-empty">
        {{ wording("暂无工作单", "No work orders") }}
      </p>
      <h3>{{ wording("设备", "Equipment") }}</h3>
      <div v-if="stations.length" class="wc-data-table-scroll">
        <table class="wc-data-table">
          <thead>
            <tr>
              <th>{{ wording("设备", "Equipment") }}</th>
              <th>{{ wording("产线", "Line") }}</th>
              <th>{{ wording("状态", "Status") }}</th>
              <th>AAS</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="station in stations" :key="station.id">
              <td>
                {{ station.name }}<small>{{ station.code }}</small>
              </td>
              <td>{{ line(station.line_id) }}</td>
              <td>{{ station.status || "—" }}</td>
              <td>{{ station.custom_fields?.aas_id || "—" }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="ws-empty">
        {{
          wording("OpenMES 尚未登记设备", "No equipment registered in OpenMES")
        }}
      </p>
    </template>
  </section>
</template>
<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from "vue";
import { api } from "../services/api";
import { wording } from "../services/workstationLocale";
const data = ref<any>(null),
  error = ref(""),
  lineId = ref(""),
  busy = ref(false),
  paused = ref(false);
const orders = computed(
  () =>
    data.value?.orders.filter(
      (o: any) => !lineId.value || String(o.line_id) === lineId.value,
    ) || [],
);
const stations = computed(
  () =>
    data.value?.workstations.filter(
      (s: any) => !lineId.value || String(s.line_id) === lineId.value,
    ) || [],
);
const line = (id: number) =>
  data.value?.lines.find((l: any) => l.id === id)?.name || "—";
const date = (value: string) =>
  value ? new Date(value).toLocaleString() : "—";
let disposed = false,
  timer: ReturnType<typeof setTimeout> | undefined;
async function load() {
  if (disposed || busy.value || paused.value || document.hidden) return;
  busy.value = true;
  try {
    const result = await api.get<any>("/api/workstation/mes", {
      timeout: 60000,
    });
    if (!disposed) {
      data.value = result.data;
      error.value = "";
    }
  } catch (e: any) {
    if (!disposed) error.value = e.message;
  } finally {
    busy.value = false;
  }
}
async function poll() {
  await load();
  if (!disposed) timer = setTimeout(poll, 10000);
}
onMounted(poll);
onUnmounted(() => {
  disposed = true;
  clearTimeout(timer);
});
</script>
