<script setup lang="ts">
import { Save, SlidersHorizontal } from "lucide-vue-next";
import { onMounted, reactive, watch } from "vue";

import { useAdminModelStore } from "../stores/adminModel";

const store = useAdminModelStore();
const form = reactive({
  defaultConversationTokenLimit: 500000,
  recentTokenBudget: 12000,
  summaryTokenBudget: 4000,
  outputTokenReserve: 4000,
  warningThreshold: 80,
  toolTimeoutSeconds: 30,
  maxToolRounds: 6,
});

watch(
  () => store.settings,
  (settings) => {
    if (!settings) return;
    form.defaultConversationTokenLimit =
      settings.default_conversation_token_limit;
    form.recentTokenBudget = settings.recent_token_budget;
    form.summaryTokenBudget = settings.summary_token_budget;
    form.outputTokenReserve = settings.output_token_reserve;
    form.warningThreshold = settings.warning_threshold;
    form.toolTimeoutSeconds = settings.tool_timeout_seconds;
    form.maxToolRounds = settings.max_tool_rounds;
  },
  { immediate: true },
);

async function save(): Promise<void> {
  await store.saveSettings({
    default_conversation_token_limit: form.defaultConversationTokenLimit,
    recent_token_budget: form.recentTokenBudget,
    summary_token_budget: form.summaryTokenBudget,
    output_token_reserve: form.outputTokenReserve,
    warning_threshold: form.warningThreshold,
    tool_timeout_seconds: form.toolTimeoutSeconds,
    max_tool_rounds: form.maxToolRounds,
  });
}

onMounted(store.load);
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">运行参数</p>
        <h1>额度与记忆</h1>
        <p>新参数只影响之后创建的会话；已有会话保留各自额度，手动覆盖除外。</p>
      </div>
      <span class="fixed-model-badge">
        <SlidersHorizontal :size="16" />
        系统级
      </span>
    </header>

    <p v-if="store.error" class="form-error" role="alert">{{ store.error }}</p>
    <p v-if="store.feedback" class="form-success" role="status">
      {{ store.feedback }}
    </p>
    <form class="admin-panel admin-form-card" @submit.prevent="save">
      <div class="admin-setting-grid">
        <label class="field">
          <span>新会话默认额度</span>
          <input
            v-model.number="form.defaultConversationTokenLimit"
            type="number"
            min="1"
            required
          />
        </label>
        <label class="field">
          <span>最近上下文预算</span>
          <input
            v-model.number="form.recentTokenBudget"
            type="number"
            min="1"
            required
          />
        </label>
        <label class="field">
          <span>摘要输出预算</span>
          <input
            v-model.number="form.summaryTokenBudget"
            type="number"
            min="1"
            required
          />
        </label>
        <label class="field">
          <span>输出预留 Tokens</span>
          <input
            v-model.number="form.outputTokenReserve"
            type="number"
            min="1"
            required
          />
        </label>
        <label class="field">
          <span>额度警告阈值（%）</span>
          <input
            v-model.number="form.warningThreshold"
            type="number"
            min="1"
            max="100"
            required
          />
        </label>
        <label class="field">
          <span>工具超时（秒）</span>
          <input
            v-model.number="form.toolTimeoutSeconds"
            type="number"
            min="1"
            max="300"
            required
          />
        </label>
        <label class="field">
          <span>最大工具轮次</span>
          <input
            v-model.number="form.maxToolRounds"
            type="number"
            min="1"
            max="20"
            required
          />
        </label>
      </div>
      <div class="admin-form-actions">
        <button
          type="submit"
          class="primary-button"
          :disabled="store.saving"
        >
          <Save :size="16" />
          保存运行参数
        </button>
      </div>
    </form>
  </section>
</template>
