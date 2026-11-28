import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import { streamChat } from "../services/stream";
import type {
  Attachment,
  Conversation,
  ConversationList,
  Message,
  MessageList,
  StreamDone,
  StreamError,
  StreamMeta,
  ToolActivity,
  ToolConfirmation,
} from "../types/api";
import { useAuthStore } from "./auth";
import { useToastStore } from "./toast";

const documentExtensions = new Set(["pdf", "docx", "txt", "md"]);
const imageExtensions = new Set(["png", "jpg", "jpeg", "webp", "gif"]);
const maximumUploadBytes = 20 * 1024 * 1024;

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
  const toast = useToastStore();
  const conversations = ref<Conversation[]>([]);
  const current = ref<Conversation | null>(null);
  const messages = ref<Message[]>([]);
  const searchQuery = ref("");
  const nextCursor = ref<string | null>(null);
  const loadingConversations = ref(false);
  const loadingMessages = ref(false);
  const isStreaming = ref(false);
  const streamId = ref<string | null>(null);
  const abortController = ref<AbortController | null>(null);
  const streamingAssistantId = ref<string | null>(null);
  const lastStreamError = ref("");
  const lastStreamRetryable = ref(false);
  const agentUnavailableReason = ref("");
  const attachments = ref<Attachment[]>([]);
  const activeAttachmentIds = ref<string[]>([]);
  const toolActivities = ref<ToolActivity[]>([]);
  const toolConfirmation = ref<ToolConfirmation | null>(null);
  const activeAttachments = computed(() =>
    attachments.value.filter((attachment) =>
      activeAttachmentIds.value.includes(attachment.id),
    ),
  );
  const uploadingCount = ref(0);
  const pollTimer = ref<number | null>(null);
  let pollStartedAt = 0;
  let pollingInFlight = false;

  function localId(prefix: string): string {
    return `${prefix}-${crypto.randomUUID()}`;
  }

  function messageById(id: string): Message | undefined {
    return messages.value.find((message) => message.id === id);
  }

  function markAssistantFailed(
    id: string,
    code: string,
    text: string,
    retryable: boolean,
  ): void {
    const assistant = messageById(id);
    if (assistant) {
      assistant.status = "failed";
      assistant.error_code = code;
    }
    lastStreamError.value = text;
    lastStreamRetryable.value = retryable;
  }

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
    agentId?: string,
  ): Promise<Conversation> {
    const body: Record<string, unknown> = {};
    if (title) body.title = title;
    if (agentId) body.agent_id = agentId;
    const conversation = await apiRequest<Conversation>(
      "/api/conversations",
      {
        method: "POST",
        body: JSON.stringify(body),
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
    stopAttachmentPolling();
    attachments.value = [];
    activeAttachmentIds.value = [];
    toolActivities.value = [];
    toolConfirmation.value = null;
    agentUnavailableReason.value = "";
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
      await loadAttachments(id);
    } catch (error) {
      if (!(await handleUnauthorized(error))) throw error;
    } finally {
      loadingMessages.value = false;
    }
  }

  async function performStream(
    path: string,
    body: Record<string, unknown>,
    temporaryUserId: string,
    temporaryAssistantId: string,
    onAccepted?: () => void,
  ): Promise<void> {
    const controller = new AbortController();
    abortController.value = controller;
    isStreaming.value = true;
    lastStreamError.value = "";
    lastStreamRetryable.value = false;
    toolActivities.value = [];
    toolConfirmation.value = null;
    agentUnavailableReason.value = "";
    streamingAssistantId.value = temporaryAssistantId;
    try {
      await streamChat(
        path,
        body,
        {
          onMeta(payload: StreamMeta) {
            onAccepted?.();
            const userMessage = messageById(temporaryUserId);
            if (userMessage) userMessage.id = payload.user_message_id;
            const assistant = messageById(temporaryAssistantId);
            if (assistant) {
              assistant.id = payload.assistant_message_id;
              assistant.citations = payload.citations;
              streamingAssistantId.value = assistant.id;
            }
            streamId.value = payload.stream_id;
          },
          onDelta(payload: { content: string }) {
            const id = streamingAssistantId.value;
            const assistant = id ? messageById(id) : undefined;
            if (assistant) assistant.content += payload.content;
          },
          onDone(payload: StreamDone) {
            const id = streamingAssistantId.value;
            const assistant = id ? messageById(id) : undefined;
            if (assistant) {
              assistant.status = payload.status;
              assistant.error_code = null;
            }
            streamingAssistantId.value = null;
            void loadConversations(true);
          },
          onError(payload: StreamError) {
            const id = streamingAssistantId.value;
            if (id) {
              markAssistantFailed(
                id,
                payload.code,
                payload.message,
                payload.retryable,
              );
            }
          },
          onToolStarted(payload: ToolActivity) {
            toolActivities.value.push(payload);
          },
          onToolFinished(payload: ToolActivity) {
            const index = toolActivities.value.findIndex(
              (activity) =>
                activity.call_id === payload.call_id ||
                activity.tool_name === payload.tool_name,
            );
            if (index >= 0) {
              toolActivities.value[index] = {
                ...toolActivities.value[index],
                ...payload,
              };
            } else {
              toolActivities.value.push(payload);
            }
          },
          onToolConfirmationRequired(payload: ToolConfirmation) {
            toolConfirmation.value = payload;
          },
        },
        controller.signal,
      );
    } catch (error) {
      const activeId = streamingAssistantId.value;
      if (error instanceof DOMException && error.name === "AbortError") {
        if (activeId) {
          const assistant = messageById(activeId);
          if (assistant) assistant.status = "stopped";
        }
      } else if (
        error instanceof ApiError &&
        ["agent_unavailable", "agent_access_denied"].includes(
          error.code ?? "",
        )
      ) {
        agentUnavailableReason.value = error.message;
        if (activeId) {
          markAssistantFailed(
            activeId,
            error.code ?? "agent_unavailable",
            error.message,
            false,
          );
        }
      } else if (!(await handleUnauthorized(error))) {
        if (activeId) {
          markAssistantFailed(
            activeId,
            "network_error",
            "连接中断，请检查网络后重试。",
            true,
          );
        }
      }
    } finally {
      isStreaming.value = false;
      abortController.value = null;
      streamId.value = null;
      streamingAssistantId.value = null;
    }
  }

  async function sendMessage(
    content: string,
    agentId?: string,
  ): Promise<void> {
    const text = content.trim();
    if (!text || isStreaming.value) return;
    if (!current.value) {
      await createConversation(undefined, agentId);
    }
    const conversation = current.value;
    if (!conversation) return;

    const temporaryUserId = localId("local-user");
    const temporaryAssistantId = localId("local-assistant");
    const now = new Date().toISOString();
    messages.value.push(
      {
        id: temporaryUserId,
        conversation_id: conversation.id,
        role: "user",
        content: text,
        status: "completed",
        model: null,
        error_code: null,
        created_at: now,
        citations: [],
      },
      {
        id: temporaryAssistantId,
        conversation_id: conversation.id,
        role: "assistant",
        content: "",
        status: "pending",
        model: null,
        error_code: null,
        created_at: new Date(Date.now() + 1).toISOString(),
        citations: [],
      },
    );

    const { default: router } = await import("../router");
    if (router.currentRoute.value.params.conversationId !== conversation.id) {
      await router.push(`/c/${conversation.id}`);
    }
    await performStream(
      `/api/conversations/${conversation.id}/messages/stream`,
      { content: text },
      temporaryUserId,
      temporaryAssistantId,
      () => {
        activeAttachmentIds.value = [];
      },
    );
  }

  async function stopStreaming(): Promise<void> {
    const conversation = current.value;
    const activeStreamId = streamId.value;
    if (conversation && activeStreamId) {
      try {
        await apiRequest<void>(
          `/api/conversations/${conversation.id}/streams/${activeStreamId}/cancel`,
          { method: "POST" },
        );
      } catch {
        // Local abort still stops generation if the cancellation request races.
      }
    }
    abortController.value?.abort();
    const assistantId = streamingAssistantId.value;
    if (assistantId) {
      const assistant = messageById(assistantId);
      if (assistant?.status === "pending") assistant.status = "stopped";
    }
    isStreaming.value = false;
    streamingAssistantId.value = null;
  }

  async function respondToolConfirmation(approved: boolean): Promise<void> {
    const conversation = current.value;
    const pending = toolConfirmation.value;
    if (!conversation || !pending) return;
    toolConfirmation.value = null;
    await apiRequest<{ approved: boolean }>(
      `/api/conversations/${conversation.id}`
        + `/tool-confirmations/${pending.confirmation_id}`,
      {
        method: "POST",
        body: JSON.stringify({ approved }),
      },
    );
  }

  async function regenerateLast(): Promise<void> {
    if (isStreaming.value || !current.value) return;
    let assistantIndex = -1;
    for (let index = messages.value.length - 1; index >= 0; index -= 1) {
      if (messages.value[index].role === "assistant") {
        assistantIndex = index;
        break;
      }
    }
    if (assistantIndex < 0) return;
    const target = messages.value[assistantIndex];
    const temporaryAssistantId = localId("local-assistant");
    messages.value.splice(assistantIndex, 1, {
      id: temporaryAssistantId,
      conversation_id: target.conversation_id,
      role: "assistant",
      content: "",
      status: "pending",
      model: null,
      error_code: null,
      created_at: new Date().toISOString(),
      citations: [],
    });
    await performStream(
      `/api/conversations/${current.value.id}/messages/${target.id}/regenerate/stream`,
      {},
      localId("unchanged-user"),
      temporaryAssistantId,
    );
  }

  async function editMessage(
    messageId: string,
    content: string,
  ): Promise<void> {
    const text = content.trim();
    if (!text) return;
    if (isStreaming.value) await stopStreaming();
    const index = messages.value.findIndex(
      (message) => message.id === messageId && message.role === "user",
    );
    if (index < 0) return;
    messages.value.splice(index);
    await sendMessage(text);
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

  async function loadAttachments(
    conversationId: string,
    startPolling = true,
  ): Promise<void> {
    try {
      attachments.value = await apiRequest<Attachment[]>(
        `/api/conversations/${conversationId}/attachments`,
      );
      if (
        startPolling &&
        attachments.value.some((attachment) =>
          ["uploaded", "processing"].includes(attachment.status),
        )
      ) {
        pollProcessingAttachments(conversationId);
      }
    } catch (error) {
      if (!(await handleUnauthorized(error))) throw error;
    }
  }

  function validateAttachment(file: File): boolean {
    const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
    if (
      !documentExtensions.has(extension) &&
      !imageExtensions.has(extension)
    ) {
      toast.error("仅支持 PDF、DOCX、TXT、Markdown 和常见图片");
      return false;
    }
    if (file.size <= 0 || file.size > maximumUploadBytes) {
      toast.error("文件大小必须在 1 字节到 20 MB 之间");
      return false;
    }
    return true;
  }

  async function uploadAttachment(file: File): Promise<void> {
    if (!validateAttachment(file)) return;
    if (!current.value) {
      const created = await createConversation();
      const { default: router } = await import("../router");
      await router.push(`/c/${created.id}`);
    }
    const conversation = current.value;
    if (!conversation) return;

    uploadingCount.value += 1;
    const form = new FormData();
    form.append("file", file);
    try {
      const uploaded = await apiRequest<Attachment>(
        `/api/conversations/${conversation.id}/attachments`,
        { method: "POST", body: form },
      );
      attachments.value = [
        uploaded,
        ...attachments.value.filter((item) => item.id !== uploaded.id),
      ];
      activeAttachmentIds.value = [
        ...activeAttachmentIds.value.filter((id) => id !== uploaded.id),
        uploaded.id,
      ];
      toast.success(`${file.name} 已上传`);
      if (uploaded.kind === "document") {
        pollProcessingAttachments(conversation.id);
      }
    } catch (error) {
      if (!(await handleUnauthorized(error))) {
        toast.error(
          error instanceof ApiError ? error.message : "文件上传失败",
        );
      }
    } finally {
      uploadingCount.value = Math.max(0, uploadingCount.value - 1);
    }
  }

  async function deleteAttachment(id: string): Promise<void> {
    try {
      await apiRequest<void>(`/api/attachments/${id}`, {
        method: "DELETE",
      });
      attachments.value = attachments.value.filter(
        (attachment) => attachment.id !== id,
      );
      activeAttachmentIds.value = activeAttachmentIds.value.filter(
        (attachmentId) => attachmentId !== id,
      );
      toast.success("附件已删除");
      if (
        !attachments.value.some((attachment) =>
          ["uploaded", "processing"].includes(attachment.status),
        )
      ) {
        stopAttachmentPolling();
      }
    } catch (error) {
      if (!(await handleUnauthorized(error))) {
        toast.error(
          error instanceof ApiError ? error.message : "附件删除失败",
        );
      }
    }
  }

  function pollProcessingAttachments(conversationId: string): void {
    stopAttachmentPolling();
    pollStartedAt = Date.now();
    pollTimer.value = window.setInterval(async () => {
      if (pollingInFlight) return;
      if (Date.now() - pollStartedAt > 5 * 60 * 1000) {
        stopAttachmentPolling();
        toast.info("文档处理时间较长，请稍后刷新查看");
        return;
      }
      pollingInFlight = true;
      try {
        await loadAttachments(conversationId, false);
        if (
          !attachments.value.some((attachment) =>
            ["uploaded", "processing"].includes(attachment.status),
          )
        ) {
          stopAttachmentPolling();
        }
      } finally {
        pollingInFlight = false;
      }
    }, 1500);
  }

  function stopAttachmentPolling(): void {
    if (pollTimer.value !== null) {
      window.clearInterval(pollTimer.value);
      pollTimer.value = null;
    }
  }

  function clearCurrent(): void {
    stopAttachmentPolling();
    attachments.value = [];
    activeAttachmentIds.value = [];
    toolActivities.value = [];
    toolConfirmation.value = null;
    agentUnavailableReason.value = "";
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
    isStreaming,
    streamId,
    abortController,
    streamingAssistantId,
    lastStreamError,
    lastStreamRetryable,
    agentUnavailableReason,
    sendMessage,
    stopStreaming,
    respondToolConfirmation,
    regenerateLast,
    editMessage,
    attachments,
    activeAttachments,
    toolActivities,
    toolConfirmation,
    uploadingCount,
    uploadAttachment,
    loadAttachments,
    deleteAttachment,
    pollProcessingAttachments,
    stopAttachmentPolling,
  };
});
