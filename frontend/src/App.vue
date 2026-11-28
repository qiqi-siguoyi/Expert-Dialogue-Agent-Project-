<script setup lang="ts">
import { RouterView } from "vue-router";
</script>

<template>
  <RouterView />
  <div
    class="toast-region"
    role="status"
    aria-live="polite"
    aria-atomic="false"
  ></div>
</template>
