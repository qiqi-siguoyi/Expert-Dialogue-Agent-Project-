<script setup lang="ts">
import { LogOut, Plus, Sparkles } from "lucide-vue-next";
import { useRouter } from "vue-router";

import { useAuthStore } from "../stores/auth";

const auth = useAuthStore();
const router = useRouter();

async function logout(): Promise<void> {
  await auth.logout();
  await router.replace("/login");
}
</script>

<template>
  <div class="chat-shell">
    <header class="temporary-header">
      <div class="auth-brand compact">
        <span class="brand-mark" aria-hidden="true">
          <Sparkles :size="20" :stroke-width="1.8" />
        </span>
        <span>Astra Chat</span>
      </div>
      <div class="temporary-actions">
        <button type="button" class="secondary-button" disabled>
          <Plus :size="17" aria-hidden="true" />
          新建对话
        </button>
        <button
          type="button"
          class="icon-button"
          aria-label="退出登录"
          @click="logout"
        >
          <LogOut :size="19" />
        </button>
      </div>
    </header>
    <main class="temporary-main">
      <span class="welcome-orb" aria-hidden="true">
        <Sparkles :size="28" :stroke-width="1.6" />
      </span>
      <p class="eyebrow">与 {{ auth.user?.display_name ?? "你" }} 同行</p>
      <h1>今天有什么可以帮你？</h1>
      <p class="temporary-copy">
        对话、连接文件，并将零散信息整理成清晰的下一步。
      </p>
    </main>
  </div>
</template>
