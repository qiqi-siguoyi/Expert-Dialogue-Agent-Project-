import { describe, expect, it } from "vitest";

import { parseSseBlock } from "../src/services/stream";

describe("parseSseBlock", () => {
  it("parses a multi-line JSON delta event", () => {
    const parsed = parseSseBlock(
      'event: delta\ndata: {"content":"你好"}',
    );
    expect(parsed).toEqual({
      event: "delta",
      data: { content: "你好" },
    });
  });

  it("returns null for comments and malformed data", () => {
    expect(parseSseBlock(": keep-alive")).toBeNull();
    expect(parseSseBlock("event: delta\ndata: nope")).toBeNull();
  });
});
