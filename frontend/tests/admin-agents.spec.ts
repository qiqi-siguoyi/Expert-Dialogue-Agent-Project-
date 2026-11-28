import { createPinia, setActivePinia } from "pinia";
import { beforeEach, expect, it, vi } from "vitest";

import { useAdminAgentsStore } from "../src/stores/adminAgents";

beforeEach(() => setActivePinia(createPinia()));

it("updates an expert agent in place", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          id: "a2",
          name: "文案专家",
          description: "新描述",
          system_prompt: "你是文案专家。",
          kind: "expert",
          is_enabled: true,
          user_ids: [],
          skill_ids: [],
          tool_ids: [],
          mcp_tool_ids: [],
        }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        },
      ),
    ),
  );
  const store = useAdminAgentsStore();
  store.items = [
    {
      id: "a2",
      name: "文案专家",
      description: "旧描述",
      system_prompt: "你是文案专家。",
      kind: "expert",
      is_enabled: true,
      user_ids: [],
      skill_ids: [],
      tool_ids: [],
      mcp_tool_ids: [],
    },
  ];

  await store.update("a2", { description: "新描述" });

  expect(store.items[0].description).toBe("新描述");
});
