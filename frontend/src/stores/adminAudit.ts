import { defineStore } from "pinia";
import { ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type { AdminAuditList, AdminAuditLog } from "../types/api";

export const useAdminAuditStore = defineStore("admin-audit", () => {
  const items = ref<AdminAuditLog[]>([]);
  const nextCursor = ref<string | null>(null);
  const action = ref("");
  const loading = ref(false);
  const error = ref("");

  async function load(
    options: { action?: string; append?: boolean } = {},
  ): Promise<void> {
    if (options.action !== undefined) action.value = options.action;
    const append = options.append ?? false;
    if (!append) {
      items.value = [];
      nextCursor.value = null;
    }
    loading.value = true;
    error.value = "";
    const params = new URLSearchParams({ limit: "30" });
    if (action.value) params.set("action", action.value);
    if (append && nextCursor.value) params.set("cursor", nextCursor.value);
    try {
      const result = await apiRequest<AdminAuditList>(
        `/api/admin/audit-logs?${params.toString()}`,
      );
      items.value = append ? [...items.value, ...result.items] : result.items;
      nextCursor.value = result.next_cursor;
    } catch (caught) {
      error.value =
        caught instanceof ApiError
          ? caught.message
          : "审计日志加载失败，请稍后重试。";
    } finally {
      loading.value = false;
    }
  }

  return {
    items,
    nextCursor,
    action,
    loading,
    error,
    load,
  };
});
