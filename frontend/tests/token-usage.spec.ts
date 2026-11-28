import { createPinia, setActivePinia } from "pinia";
import { describe, expect, it } from "vitest";

import { usedPercent } from "../src/stores/adminUsage";
import type { ConversationUsage } from "../src/types/api";

describe("conversation token usage", () => {
  it("caps the visible percentage at 100", () => {
    setActivePinia(createPinia());
    const usage: ConversationUsage = {
      conversation_id: "c1",
      token_limit: 100,
      used_input_tokens: 90,
      used_output_tokens: 20,
      used_total_tokens: 110,
      reserved_tokens: 10,
      remaining_tokens: 0,
      revision: 2,
    };

    expect(usedPercent(usage)).toBe(100);
  });
});
