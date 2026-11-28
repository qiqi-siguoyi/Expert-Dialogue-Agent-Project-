import { defineStore } from "pinia";
import { ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type {
  Conversation,
  ConversationList,
  Message,
  MessageList,
} from "../types/api";
import { useAuthStore } from "./auth";

export interface ConversationGroup {
  label: string;
  conversations: Conversation[];
}

export function groupConversations(
  conversations: Conversation[],
): ConversationGroup[] {
  const now = new Date();
  const startOfToday = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate(),
  ).getTime();
  const sevenDaysAgo = startOfToday - 6 * 24 * 60 * 60 * 1000;
  const thirtyDaysAgo = startOfToday - 29 * 24 * 60 * 60 * 1000;
  const groups: ConversationGroup[] = [
    { label: "今天", conversations: [] },
    { label: "最近 7 天", conversations: [] },
    { label: "最近 30 天", conversations: [] },
    { label: "更早", conversations: [] },
  ];

  for (const conversation of conversations) {
    const timestamp = new Date(
      conversation.last_message_at ?? conversation.created_at,
    ).getTime();
    if (timestamp >= startOfToday) {
      groups[0].conversations.push(conversation);
    } else if (timestamp >= sevenDaysAgo) {
      groups[1].conversations.push(conversation);
    } else if (timestamp >= thirtyDaysAgo) {
      groups[2].conversations.push(conversation);
    } else {
      groups[3].conversations.push(conversation);
    }
  }
  return groups.filter((group) => group.conversations.length > 0);
}

export const useChatStore = defineStore("chat", () => {
  const auth = useAuthStore();
  const conversations = ref<Conversation[]>([]);
  const current = ref<Conversation | null>(null);
  const messages = ref<Message[]>([]);
  const searchQuery = ref("");
  const nextCursor = ref<string | null>(null);
  const loadingConversations = ref(false);
  const loadingMessages = ref(false);

  async function handleUnauthorized(error: unknown): Promise<boolean> {
    if (!(error instanceof ApiError) || error.status !== 401) return false;
    auth.user = null;
    auth.initialized = true;
    const { default: router } = await import("../router");
    await router.replace("/login");
    return true;
  }

  async function loadConversations(reset = true): Promise<void> {
    if (loadingConversations.value) return;
    loadingConversations.value = true;
    try {
      const params = new URLSearchParams({ limit: "30" });
      if (searchQuery.value.trim()) {
        params.set("query", searchQuery.value.trim());
      }
      if (!reset && nextCursor.value) {
        params.set("cursor", nextCursor.value);
      }
      const page = await apiRequest<ConversationList>(
        `/api/conversations?${params.toString()}`,
      );
      if (reset) {
        conversations.value = page.items;
        nextCursor.value = page.next_cursor;
      } else {
        const existing = new Set(
          conversations.value.map((conversation) => conversation.id),
        );
        conversations.value = [
          ...conversations.value,
          ...page.items.filter(
            (conversation) => !existing.has(conversation.id),
          ),
        ];
        nextCursor.value = page.next_cursor;
      }
    } catch (error) {
      if (!(await handleUnauthorized(error))) throw error;
    } finally {
      loadingConversations.value = false;
    }
  }

  async function createConversation(
    title?: string,
  ): Promise<Conversation> {
    const conversation = await apiRequest<Conversation>(
      "/api/conversations",
      {
        method: "POST",
        body: JSON.stringify(title ? { title } : {}),
      },
    );
    conversations.value = [
      conversation,
      ...conversations.value.filter(
        (item) => item.id !== conversation.id,
      ),
    ];
    current.value = conversation;
    messages.value = [];
    return conversation;
  }

  async function selectConversation(id: string): Promise<void> {
    let conversation =
      conversations.value.find((item) => item.id === id) ?? null;
    loadingMessages.value = true;
    try {
      if (!conversation) {
        conversation = await apiRequest<Conversation>(
          `/api/conversations/${id}`,
        );
      }
      current.value = conversation;
      const response = await apiRequest<MessageList>(
        `/api/conversations/${id}/messages`,
      );
      messages.value = response.items;
    } catch (error) {
      if (!(await handleUnauthorized(error))) throw error;
    } finally {
      loadingMessages.value = false;
    }
  }

  async function renameConversation(
    id: string,
    title: string,
  ): Promise<void> {
    const updated = await apiRequest<Conversation>(
      `/api/conversations/${id}`,
      {
        method: "PATCH",
        body: JSON.stringify({ title }),
      },
    );
    conversations.value = conversations.value.map((conversation) =>
      conversation.id === id ? updated : conversation,
    );
    if (current.value?.id === id) current.value = updated;
  }

  async function deleteConversation(id: string): Promise<void> {
    try {
      await apiRequest<void>(`/api/conversations/${id}`, {
        method: "DELETE",
      });
      conversations.value = conversations.value.filter(
        (conversation) => conversation.id !== id,
      );
      if (current.value?.id === id) {
        clearCurrent();
        const { default: router } = await import("../router");
        await router.replace("/");
      }
    } catch (error) {
      if (!(await handleUnauthorized(error))) throw error;
    }
  }

  function clearCurrent(): void {
    current.value = null;
    messages.value = [];
  }

  return {
    conversations,
    current,
    messages,
    searchQuery,
    nextCursor,
    loadingConversations,
    loadingMessages,
    loadConversations,
    createConversation,
    selectConversation,
    renameConversation,
    deleteConversation,
    clearCurrent,
  };
});
