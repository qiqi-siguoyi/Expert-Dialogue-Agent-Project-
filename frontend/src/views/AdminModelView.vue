<script setup lang="ts">
import { CheckCircle2, Cpu, FlaskConical, LockKeyhole } from "lucide-vue-next";
import { onMounted, reactive, watch } from "vue";

import { useAdminModelStore } from "../stores/adminModel";

const store = useAdminModelStore();
const form = reactive({
  baseUrl: "",
  apiKey: "",
  contextLimit: 32000,
});

watch(
  () => store.config,
  (config) => {
    if (!config) return;
    form.baseUrl = config.base_url;
    form.contextLimit = config.context_token_limit;
    form.apiKey = "";
  },
  { immediate: true },
);

async function save(): Promise<void> {
  await store.saveModel({
    base_url: form.baseUrl.trim(),
    api_key: form.apiKey.trim() || undefined,
    context_token_limit: form.contextLimit,
  });
  form.apiKey = "";
}

onMounted(store.load);
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">模型网关</p>
        <h1>模型与凭据</h1>
        <p>所有请求固定通过 4.1flash 网关；API Key 加密保存，页面只能看到末四位提示。</p>
      </div>
      <span class="fixed-model-badge">
        <Cpu :size="16" />
        4.1flash
      </span>
    </header>

    <p v-if="store.error" class="form-error" role="alert">{{ store.error }}</p>
    <p v-if="store.feedback" class="form-success" role="status">
      {{ store.feedback }}
    </p>
    <div v-if="store.loading && !store.config" class="admin-loading">
      正在读取模型配置…
    </div>
    <form v-else class="admin-panel admin-form-card" @submit.prevent="save">
      <div class="admin-form-heading">
        <span class="admin-stat-icon"><Cpu :size="20" /></span>
        <div>
          <h2>OpenAI Chat Completions 兼容服务</h2>
          <p>模型名称不可修改，预览和实际请求始终使用 4.1flash。</p>
        </div>
      </div>
      <label class="field">
        <span>服务地址</span>
        <input
          v-model="form.baseUrl"
          type="url"
          placeholder="https://model.example/v1"
          required
        />
      </label>
      <label class="field">
        <span>API Key</span>
        <span class="secure-input">
          <LockKeyhole :size="17" aria-hidden="true" />
          <input
            v-model="form.apiKey"
            type="password"
            autocomplete="new-password"
            :placeholder="
              store.config?.api_key_hint
                ? `已保存 ${store.config.api_key_hint}，留空保持不变`
                : '输入模型服务 API Key'
            "
          />
        </span>
      </label>
      <label class="field">
        <span>上下文 Token 上限</span>
        <input
          v-model.number="form.contextLimit"
          type="number"
          min="1"
          required
        />
      </label>
      <div class="admin-form-actions">
        <button
          type="button"
          class="secondary-button"
          :disabled="store.saving"
          @click="store.testModel"
        >
          <FlaskConical :size="16" />
          测试连接
        </button>
        <button
          type="submit"
          class="primary-button"
          :disabled="store.saving"
        >
          <CheckCircle2 :size="16" />
          保存配置
        </button>
      </div>
      <small class="admin-form-note">
        当前测试状态：{{ store.config?.last_test_status ?? "untested" }}
      </small>
    </form>
  </section>
</template>
