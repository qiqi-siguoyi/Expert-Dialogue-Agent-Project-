<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { ApiError, apiRequest } from "../services/api";
import { useChatStore } from "../stores/chat";
import type { ConversationUsage } from "../types/api";

const props = defineProps<{ conversationId: string }>();
const chat = useChatStore();
const usage = ref<ConversationUsage | null>(null);
const loading = ref(false);

const percent = computed(() => {
  if (!usage.value || usage.value.token_limit <= 0) return 0;
  return Math.min(
    100,
    Math.round(
      ((usage.value.used_total_tokens + usage.value.reserved_tokens) /
        usage.value.token_limit) *
        100,
    ),
  );
});

const compactUsed = computed(() => {
  const value = usage.value?.used_total_tokens ?? 0;
  return value >= 1000 ? `${(value / 1000).toFixed(1)}K` : String(value);
});

const compactLimit = computed(() => {
  const value = usage.value?.token_limit ?? 0;
  return value >= 1000 ? `${Math.round(value / 1000)}K` : String(value);
});

async function load(): Promise<void> {
  if (!props.conversationId || loading.value) return;
  loading.value = true;
  try {
    usage.value = await apiRequest<ConversationUsage>(
      `/api/conversations/${props.conversationId}/usage`,
    );
  } catch (caught) {
    if (!(caught instanceof ApiError) || caught.status !== 404) {
      usage.value = null;
    }
  } finally {
    loading.value = false;
  }
}

watch(
  () => props.conversationId,
  () => void load(),
  { immediate: true },
);

watch(
  () => chat.isStreaming,
  (streaming, wasStreaming) => {
    if (wasStreaming && !streaming) void load();
  },
);
</script>

<template>
  <div
    v-if="usage"
    class="quota-pill"
    :class="{
      warning: percent >= 80 && percent < 95,
      critical: percent >= 95,
    }"
    :title="`剩余 ${usage.remaining_tokens.toLocaleString()} Tokens`"
  >
    <span class="quota-pill-label">额度</span>
    <span>{{ compactUsed }} / {{ compactLimit }}</span>
    <span class="quota-track" aria-hidden="true">
      <span :style="{ width: `${percent}%` }"></span>
    </span>
    <span class="sr-only">{{ percent }}% 已使用</span>
  </div>
</template>
