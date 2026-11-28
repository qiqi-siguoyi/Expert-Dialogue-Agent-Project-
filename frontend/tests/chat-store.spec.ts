import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useChatStore } from "../src/stores/chat";

vi.mock("../src/services/stream", () => ({
  streamChat: vi.fn(
    async (
      _path: string,
      _body: Record<string, unknown>,
      handlers: {
        onMeta: (payload: {
          stream_id: string;
          user_message_id: string;
          assistant_message_id: string;
          model: string;
          citations: [];
        }) => void;
      },
    ) => {
      handlers.onMeta({
        stream_id: "stream-1",
        user_message_id: "user-1",
        assistant_message_id: "assistant-1",
        model: "test-model",
        citations: [],
      });
    },
  ),
}));

describe("chat store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.restoreAllMocks();
  });

  it("removes a conversation only after delete succeeds", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(new Response(null, { status: 204 })),
    );
    const store = useChatStore();
    store.conversations = [
      {
        id: "c1",
        title: "待删除",
        agent_id: "00000000-0000-0000-0000-000000000041",
        token_limit: 500000,
        last_message_at: null,
        created_at: "2026-01-01T00:00:00",
        updated_at: "2026-01-01T00:00:00",
      },
    ];

    await store.deleteConversation("c1");

    expect(store.conversations).toEqual([]);
  });

  it("clears sent attachments from the composer without deleting them", async () => {
    const attachment = {
      id: "attachment-1",
      conversation_id: "conversation-1",
      original_name: "receipt.png",
      content_type: "image/png",
      size_bytes: 128,
      kind: "image" as const,
      status: "ready" as const,
      error_message: null,
      created_at: "2026-01-01T00:00:00",
      updated_at: "2026-01-01T00:00:00",
    };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        new Response(JSON.stringify(attachment), {
          status: 201,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    const store = useChatStore();
    store.current = {
      id: "conversation-1",
      title: "新对话",
      agent_id: "00000000-0000-0000-0000-000000000041",
      token_limit: 500000,
      last_message_at: null,
      created_at: "2026-01-01T00:00:00",
      updated_at: "2026-01-01T00:00:00",
    };

    await store.uploadAttachment(
      new File(["image"], "receipt.png", { type: "image/png" }),
    );
    expect(store.activeAttachments.map((item) => item.id)).toEqual([
      "attachment-1",
    ]);

    await store.sendMessage("分析这张图片");

    expect(store.activeAttachments).toEqual([]);
    expect(store.attachments.map((item) => item.id)).toEqual([
      "attachment-1",
    ]);
  });
});
