<script setup lang="ts">
import { ShieldAlert, X } from "lucide-vue-next";

import type { ToolConfirmation } from "../types/api";

defineProps<{ confirmation: ToolConfirmation | null }>();
const emit = defineEmits<{
  approve: [];
  deny: [];
}>();
</script>

<template>
  <div
    v-if="confirmation"
    class="admin-dialog-backdrop"
    @click.self="emit('deny')"
  >
    <section
      class="admin-dialog tool-confirmation-dialog"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tool-confirmation-title"
    >
      <header>
        <div>
          <p class="eyebrow">需要确认</p>
          <h2 id="tool-confirmation-title">允许执行副作用工具？</h2>
        </div>
        <button
          type="button"
          class="icon-button"
          aria-label="拒绝并关闭"
          @click="emit('deny')"
        >
          <X :size="18" />
        </button>
      </header>
      <div class="tool-confirmation-tool">
        <ShieldAlert :size="20" aria-hidden="true" />
        <div>
          <strong>{{ confirmation.tool_name }}</strong>
          <p>该工具可能修改外部系统。批准后只会执行一次。</p>
        </div>
      </div>
      <dl class="tool-confirmation-args">
        <template
          v-for="(value, key) in confirmation.arguments_summary"
          :key="key"
        >
          <dt>{{ key }}</dt>
          <dd>{{ String(value) }}</dd>
        </template>
      </dl>
      <p class="tool-confirmation-expiry">
        确认请求在 {{ confirmation.expires_at }} 过期。
      </p>
      <div class="admin-dialog-actions">
        <button type="button" class="secondary-button" @click="emit('deny')">
          拒绝
        </button>
        <button type="button" class="primary-button" @click="emit('approve')">
          允许执行一次
        </button>
      </div>
    </section>
  </div>
</template>
