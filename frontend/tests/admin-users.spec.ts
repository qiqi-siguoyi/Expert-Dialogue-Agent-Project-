import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useAdminUsersStore } from "../src/stores/adminUsers";

describe("admin users store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("replaces an approved user in the visible list", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            id: "u1",
            email: "u@example.com",
            display_name: "U",
            role: "user",
            status: "active",
            status_reason: null,
            created_at: "2026-01-01T00:00:00",
            reviewed_by_id: null,
            reviewed_at: null,
            last_login_at: null,
          }),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          },
        ),
      ),
    );
    const store = useAdminUsersStore();
    store.items = [
      {
        id: "u1",
        email: "u@example.com",
        display_name: "U",
        role: "user",
        status: "pending",
        status_reason: null,
        created_at: "2026-01-01T00:00:00",
        reviewed_by_id: null,
        reviewed_at: null,
        last_login_at: null,
      },
    ];

    await store.approve("u1");

    expect(store.items[0].status).toBe("active");
  });
});
