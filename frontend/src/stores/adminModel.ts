import { defineStore } from "pinia";
import { ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type {
  AdminSystemSettings,
  ModelConfig,
  ModelConfigUpdate,
  ModelTestResult,
} from "../types/api";

function errorMessage(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "配置请求失败，请稍后重试。";
}

export const useAdminModelStore = defineStore("admin-model", () => {
  const config = ref<ModelConfig | null>(null);
  const settings = ref<AdminSystemSettings | null>(null);
  const loading = ref(false);
  const saving = ref(false);
  const error = ref("");
  const feedback = ref("");

  async function load(): Promise<void> {
    loading.value = true;
    error.value = "";
    try {
      [config.value, settings.value] = await Promise.all([
        apiRequest<ModelConfig>("/api/admin/model"),
        apiRequest<AdminSystemSettings>("/api/admin/settings"),
      ]);
    } catch (caught) {
      error.value = errorMessage(caught);
    } finally {
      loading.value = false;
    }
  }

  async function saveModel(payload: ModelConfigUpdate): Promise<void> {
    saving.value = true;
    error.value = "";
    feedback.value = "";
    try {
      config.value = await apiRequest<ModelConfig>("/api/admin/model", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      feedback.value = "模型配置已安全保存。";
    } catch (caught) {
      error.value = errorMessage(caught);
      throw caught;
    } finally {
      saving.value = false;
    }
  }

  async function testModel(): Promise<ModelTestResult> {
    saving.value = true;
    error.value = "";
    try {
      const result = await apiRequest<ModelTestResult>(
        "/api/admin/model/test",
        { method: "POST" },
      );
      feedback.value = result.message;
      if (config.value) config.value.last_test_status = result.status;
      return result;
    } catch (caught) {
      error.value = errorMessage(caught);
      throw caught;
    } finally {
      saving.value = false;
    }
  }

  async function saveSettings(
    payload: AdminSystemSettings,
  ): Promise<void> {
    saving.value = true;
    error.value = "";
    feedback.value = "";
    try {
      settings.value = await apiRequest<AdminSystemSettings>(
        "/api/admin/settings",
        {
          method: "PUT",
          body: JSON.stringify(payload),
        },
      );
      feedback.value = "用量与记忆参数已更新。";
    } catch (caught) {
      error.value = errorMessage(caught);
      throw caught;
    } finally {
      saving.value = false;
    }
  }

  return {
    config,
    settings,
    loading,
    saving,
    error,
    feedback,
    load,
    saveModel,
    testModel,
    saveSettings,
  };
});
