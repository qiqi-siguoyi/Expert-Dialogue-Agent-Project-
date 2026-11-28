import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type { AvailableAgent, AvailableAgentList } from "../types/api";

export const useAgentStore = defineStore("agents", () => {
  const items = ref<AvailableAgent[]>([]);
  const selectedId = ref("");
  const loading = ref(false);
  const error = ref("");

  const selected = computed(
    () => items.value.find((item) => item.id === selectedId.value) ?? null,
  );

  async function load(): Promise<void> {
    loading.value = true;
    error.value = "";
    try {
      const result = await apiRequest<AvailableAgentList>(
        "/api/agents/available",
      );
      items.value = result.items;
      if (!items.value.some((item) => item.id === selectedId.value)) {
        selectedId.value =
          items.value.find((item) => item.kind === "default")?.id ??
          items.value[0]?.id ??
          "";
      }
    } catch (caught) {
      error.value =
        caught instanceof ApiError
          ? caught.message
          : "Agent 列表加载失败。";
    } finally {
      loading.value = false;
    }
  }

  function select(id: string): void {
    if (items.value.some((item) => item.id === id)) selectedId.value = id;
  }

  function reset(): void {
    selectedId.value =
      items.value.find((item) => item.kind === "default")?.id ??
      items.value[0]?.id ??
      "";
  }

  return {
    items,
    selectedId,
    selected,
    loading,
    error,
    load,
    select,
    reset,
  };
});
