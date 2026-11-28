import { defineStore } from "pinia";
import { ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type { AdminAgent } from "../types/api";

export const useAdminAgentsStore = defineStore("admin-agents", () => {
  const items = ref<AdminAgent[]>([]);
  const loading = ref(false);
  const error = ref("");

  async function load(): Promise<void> {
    loading.value = true;
    error.value = "";
    try {
      items.value = await apiRequest<AdminAgent[]>("/api/admin/agents");
    } catch (caught) {
      error.value =
        caught instanceof ApiError ? caught.message : "Agent 加载失败。";
    } finally {
      loading.value = false;
    }
  }

  async function create(payload: Record<string, unknown>): Promise<AdminAgent> {
    const agent = await apiRequest<AdminAgent>("/api/admin/agents", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    items.value = [...items.value, agent];
    return agent;
  }

  async function update(
    id: string,
    payload: Record<string, unknown>,
  ): Promise<AdminAgent> {
    const agent = await apiRequest<AdminAgent>(`/api/admin/agents/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    items.value = items.value.map((item) => (item.id === id ? agent : item));
    return agent;
  }

  async function assign(
    id: string,
    userIds: string[],
  ): Promise<AdminAgent> {
    const agent = await apiRequest<AdminAgent>(
      `/api/admin/agents/${id}/assignments`,
      {
        method: "PUT",
        body: JSON.stringify({ user_ids: userIds }),
      },
    );
    items.value = items.value.map((item) => (item.id === id ? agent : item));
    return agent;
  }

  return { items, loading, error, load, create, update, assign };
});
