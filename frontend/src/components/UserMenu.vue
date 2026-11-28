<script setup lang="ts">
import {
  LogOut,
  MoreHorizontal,
  Moon,
  Settings,
  ShieldCheck,
  SunMedium,
} from "lucide-vue-next";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { useAuthStore } from "../stores/auth";
import { useThemeStore } from "../stores/theme";

const auth = useAuthStore();
const theme = useThemeStore();
const router = useRouter();
const root = ref<HTMLElement | null>(null);
const open = ref(false);

const initials = computed(() => {
  const name = auth.user?.display_name?.trim();
  return name ? Array.from(name).slice(0, 2).join("").toUpperCase() : "A";
});
const emit = defineEmits<{
  openSettings: [];
}>();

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

function toggleTheme(): void {
  theme.toggleTheme();
  open.value = false;
}

function openSettings(): void {
  open.value = false;
  emit("openSettings");
}

async function openAdmin(): Promise<void> {
  open.value = false;
  await router.push("/admin");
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
      <button type="button" role="menuitem" @click="toggleTheme">
        <Moon v-if="theme.resolved === 'light'" :size="16" />
        <SunMedium v-else :size="16" />
        {{ theme.resolved === "light" ? "切换深色主题" : "切换浅色主题" }}
      </button>
      <button type="button" role="menuitem" @click="openSettings">
        <Settings :size="16" />
        偏好设置
      </button>
      <button
        v-if="auth.user?.role === 'admin'"
        type="button"
        role="menuitem"
        @click="openAdmin"
      >
        <ShieldCheck :size="16" />
        管理后台
      </button>
      <span class="menu-separator"></span>
      <button type="button" role="menuitem" @click="logout">
        <LogOut :size="16" />
        退出登录
      </button>
    </div>
  </div>
</template>
