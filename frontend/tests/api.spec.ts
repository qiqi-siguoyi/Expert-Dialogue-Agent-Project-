import { describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest } from "../src/services/api";

describe("apiRequest", () => {
  it("turns backend error details into ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "邮箱或密码错误" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    await expect(apiRequest("/api/auth/me")).rejects.toEqual(
      new ApiError("邮箱或密码错误", 401),
    );
  });
});
