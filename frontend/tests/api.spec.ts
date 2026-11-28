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

  it("preserves structured registration status errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            detail: {
              code: "registration_rejected",
              status: "rejected",
              reason: "资料不完整",
            },
          }),
          {
            status: 403,
            headers: { "Content-Type": "application/json" },
          },
        ),
      ),
    );

    await expect(apiRequest("/api/auth/login")).rejects.toMatchObject({
      status: 403,
      code: "registration_rejected",
      detailStatus: "rejected",
      reason: "资料不完整",
    });
  });
});
