<template>
  <section
    class="wc-program"
    :aria-label="wording('分段铆接程序', 'Segmented riveting program')"
  >
    <header>
      <h2>{{ wording("分段铆接程序", "Segmented riveting program") }}</h2>
      <span class="wc-chip"
        >{{ ordered.length }} {{ wording("段", "segments") }}</span
      >
    </header>
    <p>
      {{
        wording(
          "逐行保留锤铆、等待、流量、力矩与顶紧力。当前数字孪生按工序模拟，不替代控制器的毫秒级执行。",
          "Strike/wait durations, flow channels, torque and backing force are retained per segment. The twin simulates stages; the controller owns millisecond execution.",
        )
      }}
    </p>
    <div
      class="wc-data-table-scroll"
      tabindex="0"
      :aria-label="
        wording(
          '可横向滚动的分段参数表',
          'Horizontally scrollable segment parameters',
        )
      "
    >
      <table>
        <thead>
          <tr>
            <th>{{ wording("分段", "Segment") }}</th>
            <th>{{ wording("动作", "Action") }}</th>
            <th>{{ wording("时间", "Duration") }} (ms)</th>
            <th>{{ wording("流量路数", "Flow channels") }}</th>
            <th>{{ wording("顶紧力矩", "Seating torque") }} (%)</th>
            <th>{{ wording("顶铁力", "Backing force") }} (daN)</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="[key, row] in ordered" :key="key">
            <td>{{ row.order }}</td>
            <td>
              {{
                row.kind === "strike"
                  ? wording("锤铆", "Strike")
                  : wording("等待", "Wait")
              }}
            </td>
            <td>
              <input
                type="number"
                :value="row.duration_ms"
                :min="row.order === 1 ? 50 : 0"
                :max="row.order === 1 ? 300 : 5000"
                :disabled="disabled"
                :aria-label="fieldLabel(row.order, '时间', 'duration')"
                @input="update(key, 'duration_ms', $event)"
              />
            </td>
            <td>
              <select
                :value="row.flow_channels"
                :disabled="disabled || row.kind === 'wait'"
                :aria-label="fieldLabel(row.order, '流量路数', 'flow channels')"
                @change="update(key, 'flow_channels', $event)"
              >
                <option v-for="n in [0, 1, 2]" :key="n" :value="n">
                  {{ n }}
                </option>
              </select>
            </td>
            <td>
              <input
                type="number"
                :value="row.seating_torque_pct"
                :min="row.order === 1 ? 5 : 0"
                :max="row.order === 1 ? 30 : 100"
                :disabled="disabled"
                :aria-label="fieldLabel(row.order, '力矩', 'seating torque')"
                @input="update(key, 'seating_torque_pct', $event)"
              />
            </td>
            <td>
              <input
                type="number"
                :value="row.bucking_force_daN"
                :min="row.order === 1 ? 10 : 0"
                :max="row.order === 1 ? 60 : 100"
                :disabled="disabled"
                :aria-label="fieldLabel(row.order, '顶紧力', 'backing force')"
                @input="update(key, 'bucking_force_daN', $event)"
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
<script setup lang="ts">
import { computed } from "vue";
import { wording } from "../services/workstationLocale";
const props = defineProps<{
  segments: Record<string, any>;
  disabled: boolean;
}>();
const emit = defineEmits(["update"]);
const ordered = computed(() =>
  Object.entries(props.segments).sort((a, b) => a[1].order - b[1].order),
);
function fieldLabel(n: number, zh: string, en: string) {
  return wording(`第${n}段${zh}`, `Segment ${n} ${en}`);
}
function update(key: string, field: string, event: Event) {
  const raw = (event.target as HTMLInputElement).value;
  emit("update", {
    ...props.segments,
    [key]: { ...props.segments[key], [field]: raw === "" ? "" : Number(raw) },
  });
}
</script>
