import { describe, expect, it } from "vitest";

import { parseSseBlock } from "../src/services/stream";

describe("tool confirmation stream event", () => {
  it("parses a confirmation request without exposing raw arguments", () => {
    const parsed = parseSseBlock(
      [
        "event: tool_confirmation_required",
        'data: {"confirmation_id":"c1","tool_name":"send_report",',
        'data: "arguments_summary":{"channel":"email"},"expires_at":"soon"}',
      ].join("\n"),
    );

    expect(parsed?.event).toBe("tool_confirmation_required");
    expect(parsed?.data).toMatchObject({
      confirmation_id: "c1",
      tool_name: "send_report",
    });
  });
});
