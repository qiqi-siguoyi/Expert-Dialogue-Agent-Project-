import { defineStore } from "pinia";
import { ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type {
  ConversationUsage,
  UsageEvent,
  UsageEventList,
  UsageSummary,
} from "../types/api";

export function usedPercent(usage: ConversationUsage | null): number {
  if (!usage || usage.token_limit <= 0) return 0;
  return Math.min(
    100,
    Math.round(
      ((usage.used_total_tokens + usage.reserved_tokens) /
        usage.token_limit) *
        100,
    ),
  );
}

export const useAdminUsageStore = defineStore("admin-usage", () => {
  const summary = ref<UsageSummary | null>(null);
  const events = ref<UsageEvent[]>([]);
  const nextCursor = ref<string | null>(null);
  const conversationUsage = ref<ConversationUsage | null>(null);
  const loading = ref(false);
  const error = ref("");
  const days = ref(30);
  const purpose = ref("");

  async function loadSummary(): Promise<void> {
    loading.value = true;
    error.value = "";
    try {
      summary.value = await apiRequest<UsageSummary>(
        `/api/admin/usage/summary?days=${days.value}`,
      );
    } catch (caught) {
      error.value =
        caught instanceof ApiError
          ? caught.message
          : "用量数据加载失败，请稍后重试。";
    } finally {
      loading.value = false;
    }
  }

  async function loadEvents(append = false): Promise<void> {
    const params = new URLSearchParams({ limit: "30" });
    if (purpose.value) params.set("purpose", purpose.value);
    if (append && nextCursor.value) params.set("cursor", nextCursor.value);
    try {
      const result = await apiRequest<UsageEventList>(
        `/api/admin/usage/events?${params.toString()}`,
      );
      events.value = append ? [...events.value, ...result.items] : result.items;
      nextCursor.value = result.next_cursor;
    } catch (caught) {
      error.value =
        caught instanceof ApiError
          ? caught.message
          : "用量明细加载失败，请稍后重试。";
    }
  }

  async function loadConversation(conversationId: string): Promise<void> {
    error.value = "";
    try {
      conversationUsage.value = await apiRequest<ConversationUsage>(
        `/api/admin/conversations/${conversationId}/usage`,
      );
    } catch (caught) {
      conversationUsage.value = null;
      error.value =
        caught instanceof ApiError ? caught.message : "会话额度加载失败。";
      throw caught;
    }
  }

  async function setConversationLimit(
    conversationId: string,
    tokenLimit: number,
  ): Promise<void> {
    conversationUsage.value = await apiRequest<ConversationUsage>(
      `/api/admin/conversations/${conversationId}/token-limit`,
      {
        method: "PATCH",
        body: JSON.stringify({ token_limit: tokenLimit }),
      },
    );
  }

  return {
    summary,
    events,
    nextCursor,
    conversationUsage,
    loading,
    error,
    days,
    purpose,
    loadSummary,
    loadEvents,
    loadConversation,
    setConversationLimit,
  };
});
