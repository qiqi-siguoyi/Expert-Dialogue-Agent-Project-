import { createPinia, setActivePinia } from "pinia";
import { beforeEach, expect, it, vi } from "vitest";

import { useAgentStore } from "../src/stores/agents";

beforeEach(() => setActivePinia(createPinia()));

it("keeps the selected accessible agent for new conversations", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          items: [
            {
              id: "a1",
              name: "琦琦",
              description: "",
              kind: "default",
            },
            {
              id: "a2",
              name: "文案专家",
              description: "",
              kind: "expert",
            },
          ],
        }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        },
      ),
    ),
  );
  const store = useAgentStore();
  await store.load();
  store.select("a2");
  expect(store.selectedId).toBe("a2");
});
