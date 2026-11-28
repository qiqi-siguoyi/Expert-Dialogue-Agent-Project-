import { defineStore } from "pinia";
import { ref } from "vue";

export type ToastVariant = "success" | "info" | "error";

export interface ToastItem {
  id: number;
  variant: ToastVariant;
  message: string;
}

export const useToastStore = defineStore("toast", () => {
  const items = ref<ToastItem[]>([]);
  const timers = new Map<number, number>();
  let nextId = 1;

  function dismiss(id: number): void {
    items.value = items.value.filter((item) => item.id !== id);
    const timer = timers.get(id);
    if (timer) window.clearTimeout(timer);
    timers.delete(id);
  }

  function push(variant: ToastVariant, message: string): number {
    const id = nextId++;
    items.value = [...items.value, { id, variant, message }].slice(-4);
    const timer = window.setTimeout(() => dismiss(id), 4200);
    timers.set(id, timer);
    return id;
  }

  return {
    items,
    push,
    dismiss,
    success: (message: string) => push("success", message),
    info: (message: string) => push("info", message),
    error: (message: string) => push("error", message),
  };
});
