<script setup lang="ts">
import { AlertTriangle } from "lucide-vue-next";
import {
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  useId,
  watch,
} from "vue";

const props = withDefaults(
  defineProps<{
    open: boolean;
    title: string;
    message: string;
    confirmLabel?: string;
  }>(),
  {
    confirmLabel: "确认",
  },
);

const emit = defineEmits<{
  confirm: [];
  cancel: [];
}>();

const titleId = useId();
const messageId = useId();
const dialog = ref<HTMLElement | null>(null);

function close(): void {
  emit("cancel");
}

function onKeydown(event: KeyboardEvent): void {
  if (!props.open) return;
  if (event.key === "Escape") {
    event.preventDefault();
    close();
    return;
  }
  if (event.key !== "Tab" || !dialog.value) return;
  const focusable = Array.from(
    dialog.value.querySelectorAll<HTMLElement>(
      "button:not(:disabled), [href], input:not(:disabled), [tabindex]:not([tabindex='-1'])",
    ),
  );
  if (!focusable.length) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

watch(
  () => props.open,
  async (open) => {
    if (open) {
      document.body.style.overflow = "hidden";
      await nextTick();
      dialog.value
        ?.querySelector<HTMLElement>("[data-confirm-action]")
        ?.focus();
    } else {
      document.body.style.overflow = "";
    }
  },
);

onMounted(() => window.addEventListener("keydown", onKeydown));
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown);
  document.body.style.overflow = "";
});
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="dialog-backdrop" @click.self="close">
      <section
        ref="dialog"
        class="confirm-dialog"
        role="alertdialog"
        aria-modal="true"
        :aria-labelledby="titleId"
        :aria-describedby="messageId"
      >
        <span class="dialog-icon" aria-hidden="true">
          <AlertTriangle :size="22" />
        </span>
        <div>
          <h2 :id="titleId">{{ title }}</h2>
          <p :id="messageId">{{ message }}</p>
        </div>
        <div class="dialog-actions">
          <button type="button" class="secondary-button" @click="close">
            取消
          </button>
          <button
            type="button"
            class="danger-button"
            data-confirm-action
            @click="emit('confirm')"
          >
            {{ confirmLabel }}
          </button>
        </div>
      </section>
    </div>
  </Teleport>
</template>
