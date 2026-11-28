<script setup lang="ts">
import { RouterView } from "vue-router";

import { useToastStore } from "./stores/toast";

const toast = useToastStore();
</script>

<template>
  <RouterView />
  <div
    class="toast-region"
    role="status"
    aria-live="polite"
    aria-atomic="false"
  >
    <div
      v-for="item in toast.items"
      :key="item.id"
      class="toast-item"
      :class="item.variant"
      role="status"
    >
      <span>{{ item.message }}</span>
      <button
        type="button"
        aria-label="关闭通知"
        @click="toast.dismiss(item.id)"
      >
        ×
      </button>
    </div>
  </div>
</template>
