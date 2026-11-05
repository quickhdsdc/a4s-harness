import { ref, nextTick, onMounted, onUnmounted, type Ref } from "vue";
export function useWorkstationHover(panel: Ref<HTMLElement | undefined>) {
  const visible = ref(false),
    pinned = ref(false),
    style = ref<Record<string, string>>({});
  let anchor: HTMLElement | undefined,
    hoverTimer: ReturnType<typeof setTimeout> | undefined,
    closeTimer: ReturnType<typeof setTimeout> | undefined;
  let refocusing = false;
  function position() {
    if (!anchor || !visible.value) return;
    const rect = anchor.getBoundingClientRect(),
      workspace = anchor.closest(".wc-workspace")?.getBoundingClientRect();
    if (rect.bottom < 55 || rect.top > innerHeight) {
      close();
      return;
    }
    const leftBound = Math.max(12, (workspace?.left || 0) + 12),
      rightBound = Math.min(
        innerWidth - 12,
        (workspace?.right || innerWidth) - 12,
      );
    const width = Math.min(680, Math.max(260, rightBound - leftBound));
    const below = innerHeight - rect.bottom - 20,
      above = rect.top - 70,
      up = below < 280 && above > below;
    style.value = {
      position: "fixed",
      width: width + "px",
      left: Math.max(leftBound, Math.min(rect.left, rightBound - width)) + "px",
      ...(up
        ? { bottom: innerHeight - rect.top + 8 + "px" }
        : { top: rect.bottom + 8 + "px" }),
      maxHeight: Math.max(140, Math.min(520, up ? above : below)) + "px",
    };
  }
  async function open(element: HTMLElement, pin = false) {
    clearTimeout(hoverTimer);
    clearTimeout(closeTimer);
    anchor = element;
    visible.value = true;
    pinned.value = pin;
    position();
    if (pin) {
      await nextTick();
      panel.value?.focus({ preventScroll: true });
    }
  }
  function hover(element: HTMLElement, change: () => void) {
    if (refocusing) return;
    clearTimeout(hoverTimer);
    clearTimeout(closeTimer);
    if (pinned.value) return;
    hoverTimer = setTimeout(() => {
      change();
      void open(element);
    }, 250);
  }
  function keep() {
    clearTimeout(closeTimer);
    clearTimeout(hoverTimer);
  }
  function leave() {
    clearTimeout(hoverTimer);
    if (!pinned.value) {
      clearTimeout(closeTimer);
      closeTimer = setTimeout(() => close(), 180);
    }
  }
  function close(focus = false) {
    clearTimeout(hoverTimer);
    clearTimeout(closeTimer);
    visible.value = false;
    pinned.value = false;
    if (focus && anchor?.isConnected) {
      refocusing = true;
      anchor.focus({ preventScroll: true });
      refocusing = false;
    }
  }
  function key(event: KeyboardEvent) {
    if (event.key === "Escape" && visible.value) {
      event.preventDefault();
      event.stopPropagation();
      close(true);
    }
  }
  function outside(event: PointerEvent) {
    const target = event.target as Node;
    if (
      visible.value &&
      !panel.value?.contains(target) &&
      !anchor?.contains(target)
    )
      close();
  }
  onMounted(() => {
    document.addEventListener("keydown", key);
    document.addEventListener("pointerdown", outside);
    document.addEventListener("scroll", position, true);
    window.addEventListener("resize", position);
  });
  onUnmounted(() => {
    close();
    document.removeEventListener("keydown", key);
    document.removeEventListener("pointerdown", outside);
    document.removeEventListener("scroll", position, true);
    window.removeEventListener("resize", position);
  });
  return { visible, pinned, style, open, hover, keep, leave, close };
}
