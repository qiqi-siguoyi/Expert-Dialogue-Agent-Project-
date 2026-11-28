import { defineStore } from "pinia";
import { ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type {
  AdminUser,
  AdminUserList,
  UserStatus,
} from "../types/api";

function messageFor(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "用户数据加载失败，请稍后重试。";
}

export const useAdminUsersStore = defineStore("admin-users", () => {
  const items = ref<AdminUser[]>([]);
  const total = ref(0);
  const nextCursor = ref<string | null>(null);
  const loading = ref(false);
  const error = ref("");
  const status = ref<UserStatus | "">("");
  const query = ref("");
  let requestSequence = 0;

  async function load(
    options: {
      status?: UserStatus | "";
      query?: string;
      append?: boolean;
    } = {},
  ): Promise<void> {
    if (options.status !== undefined) status.value = options.status;
    if (options.query !== undefined) query.value = options.query;
    const append = options.append ?? false;
    if (!append) {
      items.value = [];
      total.value = 0;
      nextCursor.value = null;
    }
    const sequence = ++requestSequence;
    loading.value = true;
    error.value = "";
    const params = new URLSearchParams({ limit: "20" });
    if (status.value) params.set("status", status.value);
    if (query.value.trim()) params.set("query", query.value.trim());
    if (append && nextCursor.value) params.set("cursor", nextCursor.value);
    try {
      const result = await apiRequest<AdminUserList>(
        `/api/admin/users?${params.toString()}`,
      );
      if (sequence !== requestSequence) return;
      items.value = append ? [...items.value, ...result.items] : result.items;
      total.value = result.total;
      nextCursor.value = result.next_cursor;
    } catch (caught) {
      if (sequence === requestSequence) error.value = messageFor(caught);
    } finally {
      if (sequence === requestSequence) loading.value = false;
    }
  }

  async function loadMore(): Promise<void> {
    if (!nextCursor.value || loading.value) return;
    await load({ append: true });
  }

  function replace(user: AdminUser): void {
    const index = items.value.findIndex((item) => item.id === user.id);
    if (index === -1) return;
    items.value = items.value.map((item) =>
      item.id === user.id ? user : item,
    );
  }

  async function mutate(
    id: string,
    action: "approve" | "reject" | "disable" | "enable",
    body?: Record<string, unknown>,
  ): Promise<AdminUser> {
    error.value = "";
    try {
      const user = await apiRequest<AdminUser>(
        `/api/admin/users/${id}/${action}`,
        {
          method: "POST",
          body: body ? JSON.stringify(body) : undefined,
        },
      );
      replace(user);
      return user;
    } catch (caught) {
      error.value = messageFor(caught);
      throw caught;
    }
  }

  function approve(id: string): Promise<AdminUser> {
    return mutate(id, "approve");
  }

  function reject(id: string, reason: string): Promise<AdminUser> {
    return mutate(id, "reject", { reason });
  }

  function disable(id: string): Promise<AdminUser> {
    return mutate(id, "disable");
  }

  function enable(id: string): Promise<AdminUser> {
    return mutate(id, "enable");
  }

  return {
    items,
    total,
    nextCursor,
    loading,
    error,
    status,
    query,
    load,
    loadMore,
    approve,
    reject,
    disable,
    enable,
  };
});
