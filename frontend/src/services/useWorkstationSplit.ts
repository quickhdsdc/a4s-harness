import { computed, onMounted, onUnmounted, ref, type Ref } from "vue";

const STORAGE_KEY = "a4s.workstation.mainShare";
export function useWorkstationSplit(container: Ref<HTMLElement | null>) {
  const saved = Number(localStorage.getItem(STORAGE_KEY));
  const share = ref(
    Number.isFinite(saved) && saved > 0.2 && saved < 0.9 ? saved : 0.7,
  );
  const width = ref(1600),
    dragging = ref(false);
  let observer: ResizeObserver | undefined,
    pointer: number | null = null,
    initial = share.value;
  const available = computed(() => Math.max(1, width.value - 10));
  const min = computed(
    () => Math.min(560, available.value * 0.58) / available.value,
  );
  const max = computed(
    () => 1 - Math.min(360, available.value * 0.38) / available.value,
  );
  const clamp = (value: number) =>
    Math.min(max.value, Math.max(min.value, value));
  const actual = computed(() => clamp(share.value));
  const style = computed(() => ({
    gridTemplateColumns: `minmax(0,${actual.value}fr) 10px minmax(0,${1 - actual.value}fr)`,
  }));
  function persist() {
    localStorage.setItem(STORAGE_KEY, String(share.value));
  }
  function adjust(pixels: number) {
    share.value = clamp(actual.value + pixels / available.value);
    persist();
  }
  function reset() {
    share.value = clamp(0.7);
    persist();
  }
  function down(event: PointerEvent) {
    if (event.button !== 0) return;
    pointer = event.pointerId;
    initial = share.value;
    dragging.value = true;
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    event.preventDefault();
  }
  function move(event: PointerEvent) {
    if (!dragging.value || event.pointerId !== pointer || !container.value)
      return;
    share.value = clamp(
      (event.clientX - container.value.getBoundingClientRect().left - 5) /
        available.value,
    );
  }
  function end(event: PointerEvent) {
    if (event.pointerId !== pointer) return;
    dragging.value = false;
    pointer = null;
    persist();
  }
  function cancel() {
    if (dragging.value) {
      share.value = initial;
      dragging.value = false;
      pointer = null;
    }
  }
  function key(event: KeyboardEvent) {
    if (event.key === "ArrowLeft") adjust(event.shiftKey ? -60 : -24);
    else if (event.key === "ArrowRight") adjust(event.shiftKey ? 60 : 24);
    else if (event.key === "Home") reset();
    else if (event.key === "End") {
      share.value = max.value;
      persist();
    } else if (event.key === "Escape") cancel();
    else return;
    event.preventDefault();
  }
  onMounted(() => {
    observer = new ResizeObserver((entries) => {
      width.value = entries[0].contentRect.width;
    });
    if (container.value) observer.observe(container.value);
  });
  onUnmounted(() => {
    observer?.disconnect();
    cancel();
  });
  return {
    style,
    dragging,
    down,
    move,
    end,
    cancel,
    key,
    reset,
    adjust,
    value: computed(() => Math.round(actual.value * 100)),
    minimum: computed(() => Math.round(min.value * 100)),
    maximum: computed(() => Math.round(max.value * 100)),
  };
}
