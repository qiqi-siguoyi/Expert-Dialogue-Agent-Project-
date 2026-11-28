<script setup lang="ts">
import {
  LogOut,
  MoreHorizontal,
  Moon,
  Settings,
  SunMedium,
} from "lucide-vue-next";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { useAuthStore } from "../stores/auth";

const auth = useAuthStore();
const router = useRouter();
const root = ref<HTMLElement | null>(null);
const open = ref(false);

const initials = computed(() => {
  const name = auth.user?.display_name?.trim();
  return name ? Array.from(name).slice(0, 2).join("").toUpperCase() : "A";
});

function onDocumentPointer(event: PointerEvent): void {
  if (open.value && !root.value?.contains(event.target as Node)) {
    open.value = false;
  }
}

async function logout(): Promise<void> {
  open.value = false;
  await auth.logout();
  await router.replace("/login");
}

onMounted(() => document.addEventListener("pointerdown", onDocumentPointer));
onBeforeUnmount(() =>
  document.removeEventListener("pointerdown", onDocumentPointer),
);
</script>

<template>
  <div ref="root" class="user-menu-root">
    <button
      type="button"
      class="user-menu-trigger"
      :aria-expanded="open"
      aria-haspopup="menu"
      @click="open = !open"
    >
      <span class="user-avatar">{{ initials }}</span>
      <span class="user-menu-copy">
        <strong>{{ auth.user?.display_name }}</strong>
        <small>{{ auth.user?.email }}</small>
      </span>
      <MoreHorizontal :size="18" aria-hidden="true" />
    </button>
    <div v-if="open" class="user-menu-popover" role="menu">
      <button type="button" role="menuitem" disabled>
        <SunMedium :size="16" />
        主题设置
      </button>
      <button type="button" role="menuitem" disabled>
        <Settings :size="16" />
        偏好设置
      </button>
      <span class="menu-separator"></span>
      <button type="button" role="menuitem" @click="logout">
        <LogOut :size="16" />
        退出登录
      </button>
    </div>
  </div>
</template>
