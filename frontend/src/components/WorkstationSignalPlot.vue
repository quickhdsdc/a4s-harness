<template>
  <div class="ws-signal-plot" ref="container">
    <p v-if="!points.length" class="ws-empty">
      {{ wording("暂无数据", "No data") }}
    </p>
    <svg
      v-else
      :viewBox="`0 0 ${width} 250`"
      role="img"
      :aria-label="`${label} · ${unit} · ${points.length}`"
    >
      <g v-for="tick in ticks" :key="tick.value">
        <line
          x1="78"
          :x2="width - 20"
          :y1="tick.y"
          :y2="tick.y"
          stroke="#e3eaf0"
        />
        <text x="68" :y="tick.y + 5" text-anchor="end">
          {{ number(tick.value) }}
        </text>
      </g>
      <path :d="path" fill="none" stroke="#176b9f" stroke-width="2.2" />
      <circle
        v-for="(point, i) in points"
        :key="i"
        :cx="x(point[0])"
        :cy="y(point[1])"
        r="2.2"
        fill="#176b9f"
      >
        <title>{{ time(point[0]) }} · {{ number(point[1]) }} {{ unit }}</title>
      </circle>
      <text x="78" y="241">{{ time(bounds.x0) }}</text>
      <text :x="width - 20" y="241" text-anchor="end">
        {{ time(bounds.x1) }}
      </text>
      <text x="78" y="17">{{ unit }}</text>
    </svg>
  </div>
</template>
<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from "vue";
import { wording, workcellLanguage } from "../services/workstationLocale";
const props = withDefaults(
  defineProps<{
    points: number[][];
    unit?: string;
    label?: string;
    xUnit?: string;
  }>(),
  { unit: "", label: "", xUnit: "epoch" },
);
const container = ref<HTMLElement>(),
  width = ref(720);
let observer: ResizeObserver | undefined;
onMounted(() => {
  observer = new ResizeObserver(() => {
    width.value = Math.max(
      300,
      Math.min(720, container.value?.clientWidth || 720),
    );
  });
  if (container.value) observer.observe(container.value);
});
onUnmounted(() => observer?.disconnect());
const bounds = computed(() => {
  const xs = props.points.map((p) => p[0]),
    ys = props.points.map((p) => p[1]);
  let lo = Math.min(...ys),
    hi = Math.max(...ys);
  const margin = hi === lo ? Math.max(Math.abs(lo) * 0.05, 1) : (hi - lo) * 0.1;
  return {
    x0: Math.min(...xs),
    x1: Math.max(...xs),
    y0: lo - margin,
    y1: hi + margin,
  };
});
const x = (v: number) =>
  78 +
  ((v - bounds.value.x0) / (bounds.value.x1 - bounds.value.x0 || 1)) *
    (width.value - 98);
const y = (v: number) =>
  210 -
  ((v - bounds.value.y0) / (bounds.value.y1 - bounds.value.y0 || 1)) * 180;
const ticks = computed(() =>
  Array.from({ length: 4 }, (_, i) => {
    const value =
      bounds.value.y0 + ((bounds.value.y1 - bounds.value.y0) * i) / 3;
    return { value, y: y(value) };
  }),
);
const path = computed(() =>
  props.points
    .map(
      (p, i) =>
        `${i && (props.xUnit !== "epoch" || p[0] - props.points[i - 1][0] <= 10) ? "L" : "M"}${x(p[0])},${y(p[1])}`,
    )
    .join(" "),
);
const number = (v: number) =>
  new Intl.NumberFormat(workcellLanguage.value === "zh" ? "zh-CN" : "en-GB", {
    maximumFractionDigits: 3,
  }).format(v);
const time = (v: number) =>
  props.xUnit === "epoch"
    ? new Date(v * 1000).toLocaleTimeString(
        workcellLanguage.value === "zh" ? "zh-CN" : "en-GB",
      )
    : `${number(v)} ${props.xUnit === "sample" ? wording("样本", "sample") : props.xUnit}`;
</script>
