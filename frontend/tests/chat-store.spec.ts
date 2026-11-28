import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useChatStore } from "../src/stores/chat";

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
        last_message_at: null,
        created_at: "2026-01-01T00:00:00",
        updated_at: "2026-01-01T00:00:00",
      },
    ];

    await store.deleteConversation("c1");

    expect(store.conversations).toEqual([]);
  });
});
