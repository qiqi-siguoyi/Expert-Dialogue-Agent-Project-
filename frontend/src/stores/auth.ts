import { defineStore } from "pinia";
import { ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type { User } from "../types/api";

export const useAuthStore = defineStore("auth", () => {
  const user = ref<User | null>(null);
  const initialized = ref(false);
  const loading = ref(false);

  async function bootstrap(): Promise<void> {
    if (initialized.value) return;
    try {
      user.value = await apiRequest<User>("/api/auth/me");
      initialized.value = true;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        user.value = null;
        initialized.value = true;
        return;
      }
      throw error;
    }
  }

  async function login(email: string, password: string): Promise<void> {
    loading.value = true;
    try {
      user.value = await apiRequest<User>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      initialized.value = true;
    } finally {
      loading.value = false;
    }
  }

  async function register(
    email: string,
    displayName: string,
    password: string,
  ): Promise<void> {
    loading.value = true;
    try {
      user.value = await apiRequest<User>("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          email,
          display_name: displayName,
          password,
        }),
      });
      initialized.value = true;
    } finally {
      loading.value = false;
    }
  }

  async function logout(): Promise<void> {
    user.value = null;
    initialized.value = true;
    try {
      await apiRequest<void>("/api/auth/logout", { method: "POST" });
    } catch {
      // Local logout still completes when the session has already expired.
    }
  }

  return {
    user,
    initialized,
    loading,
    bootstrap,
    login,
    register,
    logout,
  };
});
