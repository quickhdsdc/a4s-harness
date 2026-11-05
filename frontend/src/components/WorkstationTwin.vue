<template>
  <div class="wc-twin" :class="{ moving: state.phase === 'running' }">
    <div class="wc-twin-heading">
      <div>
        <h2>{{ wt("digitalTwin") }}</h2>
      </div>
      <slot name="controls"
        ><span class="wc-chip">{{ wt("simulation") }}</span></slot
      >
    </div>
    <svg
      class="wc-twin-svg"
      viewBox="0 0 1000 440"
      role="img"
      :aria-label="
        wording(
          '壁板两侧的制孔机器人、顶紧机器人和工装数字孪生示意图',
          'Twin schematic showing a drilling robot, backing robot and panel fixture',
        )
      "
    >
      <defs>
        <linearGradient id="wc-panel" x1="0" x2="1">
          <stop stop-color="#c7d2d8" />
          <stop offset=".48" stop-color="#f5f8fa" />
          <stop offset="1" stop-color="#a8b8c1" />
        </linearGradient>
        <linearGradient id="wc-orange" x1="0" x2="1">
          <stop stop-color="#e76118" />
          <stop offset=".5" stop-color="#f98b32" />
          <stop offset="1" stop-color="#cf4e0b" />
        </linearGradient>
        <linearGradient id="wc-metal" x1="0" y1="0" x2="1" y2="1">
          <stop stop-color="#798995" />
          <stop offset=".5" stop-color="#b1bec6" />
          <stop offset="1" stop-color="#536671" />
        </linearGradient>
        <pattern
          id="wc-grid"
          width="48"
          height="24"
          patternUnits="userSpaceOnUse"
          patternTransform="matrix(1 .22 -1 .22 500 280)"
        >
          <path d="M48 0H0V24" stroke="#dce4e9" stroke-width="1" fill="none" />
        </pattern>
        <filter id="wc-shadow"><feGaussianBlur stdDeviation="8" /></filter>
      </defs>
      <g
        :transform="`translate(${500 * (1 - zoom)} ${220 * (1 - zoom)}) scale(${zoom})`"
      >
        <path d="M60 285 535 190 960 307 505 435Z" fill="#f4f7f9" />
        <path d="M60 285 535 190 960 307 505 435Z" fill="url(#wc-grid)" />
        <ellipse
          cx="510"
          cy="346"
          rx="279"
          ry="24"
          fill="#496273"
          opacity=".12"
          filter="url(#wc-shadow)"
        />
        <!-- Floor rails and fixture frame -->
        <path d="M100 345 438 268 455 278 117 356Z" fill="#b2c1ca" />
        <path d="M119 350 447 276" stroke="#7c909d" stroke-width="3" />
        <path d="M650 300 882 355 899 346 667 292Z" fill="#b2c1ca" />
        <path d="M660 297 889 350" stroke="#7c909d" stroke-width="3" />
        <a
          :href="resourceLinks?.fixture"
          target="_blank"
          rel="noopener noreferrer"
          @click="select('fixture')"
          role="link"
          tabindex="0"
          :aria-label="wt('fixture')"
          class="wc-scene-resource"
        >
          <path d="M465 345 620 315 665 326 510 360Z" fill="#8095a2" />
          <path d="M465 345V356L510 372V360Z" fill="#607784" />
          <path d="M510 360V372L665 338V326Z" fill="#96a9b4" />
          <path d="M470 146V338L489 344V140Z" fill="#638292" />
          <path d="M620 109V311L639 317V102Z" fill="#638292" />
          <path d="M459 133 624 93 644 101 479 143Z" fill="#93abb8" />
          <path
            d="M476 153Q530 91 625 118L625 302Q541 282 476 337Z"
            fill="url(#wc-panel)"
            stroke="#8a9fac"
            stroke-width="1.5"
          />
          <path
            d="M476 153Q530 91 625 118L633 112Q542 84 484 145Z"
            fill="#e0e8ed"
            stroke="#93a8b5"
          />
          <path d="M625 118 633 112V296L625 302Z" fill="#8da4b2" />
          <path
            v-for="x in [494, 530, 568, 606]"
            :key="x"
            :d="`M${x} ${x === 494 ? 141 : 122}V${x === 494 ? 322 : 303}`"
            fill="none"
            stroke="#a8b8c1"
            stroke-width="2"
          />
          <path
            d="M480 207Q542 161 623 179M480 273Q542 228 623 243"
            stroke="#b1c0c9"
            fill="none"
          />
          <path
            d="M468 174 486 168V184L468 190Z M618 138 635 134V149L618 154Z M468 298 486 290V307L468 315Z M618 276 635 272V287L618 292Z"
            fill="#536c7a"
          />
          <path
            v-if="selectedResource === 'fixture'"
            d="M462 146Q530 80 638 106V307Q542 290 462 347Z"
            stroke="#1764a1"
            stroke-width="2"
            stroke-dasharray="6 5"
            fill="none"
          />
        </a>
        <!-- Backing robot, on the far side of the panel -->
        <a
          :href="resourceLinks?.r2"
          target="_blank"
          rel="noopener noreferrer"
          @click="select('r2')"
          role="link"
          tabindex="0"
          :aria-label="wt('backingRobot')"
          class="wc-scene-resource"
        >
          <ellipse
            v-if="selectedResource === 'r2'"
            cx="770"
            cy="317"
            rx="75"
            ry="20"
            fill="none"
            stroke="#1764a1"
            stroke-width="1.5"
            stroke-dasharray="5 4"
          />
          <path d="M720 306 768 294 815 307 770 322Z" fill="#a4b5bf" />
          <path d="M720 306V322L770 338V322Z" fill="#718895" />
          <path d="M770 322V338L815 323V307Z" fill="#8da3b0" />
          <path
            d="M746 299V272Q766 257 791 274V301Q771 313 746 299Z"
            fill="#424f58"
          />
          <path
            d="M751 278V241L786 231V277Q766 291 751 278Z"
            fill="url(#wc-orange)"
            stroke="#bf500e"
          />
          <g
            class="wc-robot-arm wc-r2-arm"
            :transform="`rotate(${r2Pose.shoulder} 774 246)`"
          >
            <path
              d="M766 246 798 154 823 159 789 259Z"
              fill="url(#wc-orange)"
              stroke="#bf500e"
              stroke-width="2"
            />
            <g :transform="`rotate(${r2Pose.elbow} 808 165)`">
              <path
                d="M804 155 685 121 672 146 802 179Z"
                fill="url(#wc-orange)"
                stroke="#bf500e"
                stroke-width="2"
              />
              <circle cx="808" cy="165" r="21" fill="#d35c13" />
              <ellipse cx="811" cy="163" rx="14" ry="17" fill="#42505a" />
              <ellipse cx="813" cy="161" rx="6" ry="8" fill="#96a5ad" />
              <path
                d="M685 123 652 161 669 178 702 143Z"
                fill="#dc661b"
                stroke="#b94e0d"
              />
              <ellipse cx="681" cy="134" rx="17" ry="19" fill="#48555f" />
              <ellipse cx="683" cy="133" rx="9" ry="11" fill="#9aabb5" />
              <path d="M655 161 620 190 632 207 671 179Z" fill="#5f7481" />
              <path d="M620 190 603 202 614 217 632 207Z" fill="#96abb6" />
              <path
                d="M808 165L692 116Q660 119 649 161"
                stroke="#303d46"
                stroke-width="5"
                fill="none"
              />
            </g>
            <path
              d="M774 252Q739 171 808 165"
              stroke="#303d46"
              stroke-width="5"
              fill="none"
            />
          </g>
          <text
            x="749"
            y="269"
            fill="white"
            font-size="11"
            font-weight="700"
            transform="rotate(-12 749 269)"
          >
            R2
          </text>
        </a>
        <!-- Front drilling / riveting robot -->
        <a
          :href="resourceLinks?.r1"
          target="_blank"
          rel="noopener noreferrer"
          @click="select('r1')"
          role="link"
          tabindex="0"
          :aria-label="wt('toolRobot')"
          class="wc-scene-resource wc-front-robot"
        >
          <ellipse
            v-if="selectedResource === 'r1'"
            cx="284"
            cy="344"
            rx="78"
            ry="23"
            fill="none"
            stroke="#1764a1"
            stroke-width="1.5"
            stroke-dasharray="5 4"
          />
          <path d="M225 326 278 313 336 329 281 346Z" fill="#9aadb9" />
          <path d="M225 326V344L281 362V346Z" fill="#6c8392" />
          <path d="M281 346V362L336 345V329Z" fill="#839ca9" />
          <path
            d="M252 323V292Q281 276 308 292V324Q281 341 252 323Z"
            fill="#3c4b56"
          />
          <path
            d="M258 299 249 251 289 239 303 297Q279 312 258 299Z"
            fill="url(#wc-orange)"
            stroke="#bd4f0b"
            stroke-width="2"
          />
          <g
            class="wc-robot-arm wc-r1-arm"
            :transform="`rotate(${r1Pose.shoulder} 272 250)`"
          >
            <path
              d="M255 258 202 172 228 153 287 242Z"
              fill="url(#wc-orange)"
              stroke="#b94e0d"
              stroke-width="2"
            />
            <g :transform="`rotate(${r1Pose.elbow} 217 169)`">
              <path
                d="M215 151 377 117 388 144 229 183Z"
                fill="url(#wc-orange)"
                stroke="#b94e0d"
                stroke-width="2"
              />
              <path
                d="M220 153 379 122 382 132 220 169Z"
                fill="#ffab62"
                opacity=".7"
              />
              <ellipse
                cx="217"
                cy="169"
                rx="23"
                ry="25"
                fill="#e26b20"
                stroke="#bc4d0b"
              />
              <ellipse cx="214" cy="169" rx="16" ry="18" fill="#3c4b56" />
              <ellipse cx="213" cy="169" rx="7" ry="9" fill="#9cabb5" />
              <path
                d="M377 119 420 172 401 192 369 144Z"
                fill="url(#wc-orange)"
                stroke="#b94e0d"
                stroke-width="2"
              />
              <ellipse cx="379" cy="132" rx="19" ry="21" fill="#3e4d58" />
              <ellipse cx="377" cy="131" rx="10" ry="12" fill="#9aabb5" />
              <path d="M403 177 440 191 428 214 394 199Z" fill="#4b5e6b" />
              <path
                d="M438 188 475 207 460 236 423 216Z"
                fill="url(#wc-metal)"
                stroke="#657f8f"
                stroke-width="1.5"
              />
              <path d="M444 199 472 213 466 224 438 210Z" fill="#dce4e8" />
              <path d="M471 214 495 227 489 236 465 224Z" fill="#384d5b" />
              <path d="M494 231 512 240" stroke="#6e8593" stroke-width="4" />
              <path
                d="M217 169L374 111Q400 108 426 175L456 191"
                stroke="#2e3d48"
                stroke-width="6"
                fill="none"
              />
            </g>
            <path
              d="M272 255Q246 203 217 169"
              stroke="#2e3d48"
              stroke-width="6"
              fill="none"
            />
            <path
              d="M281 256Q260 205 217 169"
              stroke="#7f929f"
              stroke-width="2"
              fill="none"
            />
          </g>
          <text
            x="263"
            y="280"
            fill="white"
            font-size="14"
            font-weight="700"
            transform="rotate(-12 263 280)"
          >
            R1
          </text>
        </a>
        <!-- Selectable hole markers, independent of resource controls -->
        <g
          v-for="hole in holes"
          :key="hole.id"
          role="button"
          tabindex="0"
          :aria-label="`${wt('hole')} ${hole.id}: ${wt(hole.id <= state.completed_holes ? 'done' : hole.id === state.selected_hole ? 'current' : 'pending')}`"
          @click="emit('hole', hole.id)"
          @keydown.enter="emit('hole', hole.id)"
          @keydown.space.prevent="emit('hole', hole.id)"
          class="wc-hole-target"
        >
          <circle :cx="hole.x" :cy="hole.y" r="12" fill="transparent" />
          <circle
            :cx="hole.x"
            :cy="hole.y"
            :r="hole.id === selectedHole ? 5.5 : 3.8"
            :fill="
              hole.id <= state.completed_holes
                ? '#25816a'
                : hole.id === state.selected_hole
                  ? '#1764a1'
                  : '#fff'
            "
            :stroke="hole.id === selectedHole ? '#1764a1' : '#6f8796'"
            stroke-width="1.5"
          />
          <circle
            v-if="hole.id === state.selected_hole && state.phase === 'running'"
            :cx="hole.x"
            :cy="hole.y"
            r="10"
            fill="none"
            stroke="#1764a1"
            stroke-dasharray="3 3"
            class="wc-active-hole"
          />
        </g>
        <g fill="none" stroke="#a5b6c2" stroke-width="1">
          <path d="M235 167H153V107H76" />
          <path d="M802 164H868V92H937" />
          <path d="M602 287H681V381H900" />
        </g>
        <g font-family="inherit" fill="#4e6372">
          <text x="76" y="95" font-size="12">R1 · {{ wt("tool") }}</text>
          <text x="936" y="80" text-anchor="end" font-size="12">
            R2 · {{ wt("backing") }}
          </text>
          <text x="900" y="400" text-anchor="end" font-size="12">
            {{ wt("fixture") }}
          </text>
        </g>
        <g font-family="inherit" fill="#7a8d9a" font-size="10">
          <path
            d="M67 380V351M67 380 95 386M67 380 46 393"
            stroke="#a5b6c2"
            fill="none"
          />
          <text x="62" y="346">Z</text>
          <text x="99" y="392">X</text>
          <text x="35" y="402">Y</text>
        </g>
      </g>
    </svg>
    <div class="wc-twin-footer">
      <div class="wc-zoom">
        <button
          @click="zoom = Math.max(0.8, zoom - 0.1)"
          :aria-label="wording('缩小', 'Zoom out')"
        >
          −</button
        ><button
          @click="zoom = 1"
          :aria-label="wording('重置视图', 'Reset view')"
        >
          {{ Math.round(zoom * 100) }}%</button
        ><button
          @click="zoom = Math.min(1.4, zoom + 0.1)"
          :aria-label="wording('放大', 'Zoom in')"
        >
          +
        </button>
      </div>
    </div>
  </div>
</template>
<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
import {
  solveArm,
  motionTargets,
  approach,
  parkedTargets,
} from "../services/drillingMotion.mjs";
import { wt, wording } from "../services/workstationLocale";
const props = defineProps<{
  state: any;
  selectedResource: string;
  selectedHole: number;
  resourceLinks?: Record<string, string>;
}>();
const emit = defineEmits(["resource", "hole"]);
const zoom = ref(1);
const targets = ref(parkedTargets());
const r1Pose = computed(() => solveArm("r1", targets.value.r1)),
  r2Pose = computed(() => solveArm("r2", targets.value.r2));
let frame = 0,
  last = 0,
  elapsed = 0;
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
watch(
  () => [props.state.step, props.state.selected_hole, props.state.execution_id],
  () => {
    elapsed = 0;
  },
);
function animate(now: number) {
  const dt = last ? Math.min(0.05, (now - last) / 1000) : 0;
  last = now;
  if (!document.hidden) {
    if (props.state.phase === "running") {
      elapsed += dt;
      const desired = motionTargets(
        props.state.step,
        props.state.selected_hole,
        reduced.matches ? 2 : elapsed,
      );
      targets.value = {
        r1: approach(targets.value.r1, desired.r1, reduced.matches ? 1 : dt),
        r2: approach(targets.value.r2, desired.r2, reduced.matches ? 1 : dt),
      };
    } else if (["ready", "completed"].includes(props.state.phase)) {
      const parked = parkedTargets();
      targets.value = {
        r1: approach(targets.value.r1, parked.r1, dt),
        r2: approach(targets.value.r2, parked.r2, dt),
      };
    }
  }
  if (["ready", "completed"].includes(props.state.phase)) {
    const parked = parkedTargets();
    if (
      Math.hypot(
        ...targets.value.r1.map((v: number, i: number) => v - parked.r1[i]),
      ) +
        Math.hypot(
          ...targets.value.r2.map((v: number, i: number) => v - parked.r2[i]),
        ) <
      0.02
    ) {
      last = 0;
      return;
    }
  }
  if (!["paused", "fault"].includes(props.state.phase))
    frame = requestAnimationFrame(animate);
}
watch(
  () => props.state.phase,
  () => {
    cancelAnimationFrame(frame);
    last = 0;
    if (!["paused", "fault"].includes(props.state.phase))
      frame = requestAnimationFrame(animate);
  },
);
onMounted(() => {
  frame = requestAnimationFrame(animate);
});
onUnmounted(() => cancelAnimationFrame(frame));
function select(id: string) {
  emit("resource", id);
}
const holes = Array.from({ length: 12 }, (_, i) => ({
  id: i + 1,
  x: 514 + (i % 3) * 38,
  y: 166 + Math.floor(i / 3) * 41 - (i % 3) * 9,
}));
</script>
