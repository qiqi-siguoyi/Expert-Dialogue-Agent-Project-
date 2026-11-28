<script setup lang="ts">
import { CheckCircle2, LoaderCircle, XCircle } from "lucide-vue-next";

import type { ToolActivity } from "../types/api";

defineProps<{ activities: ToolActivity[] }>();

function label(status: string): string {
  if (status === "completed") return "已完成";
  if (status === "failed") return "失败";
  if (status === "denied") return "已拒绝";
  if (status === "limit_reached") return "达到轮次上限";
  return "执行中";
}
</script>

<template>
  <div class="tool-activity" aria-live="polite">
    <span
      v-for="activity in activities"
      :key="activity.call_id ?? activity.tool_name"
      class="tool-activity-chip"
      :class="activity.status"
    >
      <LoaderCircle
        v-if="activity.status === 'running'"
        class="spin"
        :size="13"
      />
      <XCircle
        v-else-if="
          activity.status === 'failed' || activity.status === 'denied'
        "
        :size="13"
      />
      <CheckCircle2 v-else :size="13" />
      {{ activity.tool_name }} · {{ label(activity.status) }}
    </span>
  </div>
</template>
