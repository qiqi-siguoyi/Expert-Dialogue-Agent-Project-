<script setup lang="ts">
import { Menu, Sparkles } from "lucide-vue-next";
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import AppSidebar from "../components/AppSidebar.vue";
import WelcomeScreen from "../components/WelcomeScreen.vue";
import { useAuthStore } from "../stores/auth";
import { useChatStore } from "../stores/chat";

const auth = useAuthStore();
const chat = useChatStore();
const route = useRoute();
const router = useRouter();
const mobileSidebarOpen = ref(false);

const suggestions = [
  {
    title: "帮我润色一段文字",
    description: "让表达更清晰、自然",
  },
  {
    title: "总结一份长文档",
    description: "提炼结论和关键细节",
  },
  {
    title: "制定今天的计划",
    description: "按优先级安排下一步",
  },
  {
    title: "解释一个复杂概念",
    description: "用简单例子逐步说明",
  },
];

const currentTitle = computed(() => chat.current?.title ?? "新对话");

watch(
  () => route.params.conversationId,
  async (value) => {
    const id = typeof value === "string" ? value : null;
    if (!id) {
      chat.clearCurrent();
      return;
    }
    try {
      await chat.selectConversation(id);
    } catch {
      await router.replace("/");
    }
  },
  { immediate: true },
);

async function startSuggestion(prompt: string): Promise<void> {
  void prompt;
  const conversation = await chat.createConversation();
  await router.push(`/c/${conversation.id}`);
}
</script>

<template>
  <div class="workspace-shell">
    <AppSidebar
      :mobile-open="mobileSidebarOpen"
      @close="mobileSidebarOpen = false"
      @created="mobileSidebarOpen = false"
    />

    <section class="chat-workspace">
      <header class="chat-topbar">
        <button
          type="button"
          class="icon-button mobile-sidebar-trigger"
          aria-label="打开侧栏"
          @click="mobileSidebarOpen = true"
        >
          <Menu :size="20" />
        </button>
        <div class="chat-title">
          <span class="title-status-dot" aria-hidden="true"></span>
          <strong>{{ currentTitle }}</strong>
        </div>
        <span class="topbar-brand">
          <Sparkles :size="16" aria-hidden="true" />
          Astra
        </span>
      </header>

      <main class="chat-stage">
        <WelcomeScreen
          :display-name="auth.user?.display_name ?? '你'"
          :suggestions="suggestions"
          @select="startSuggestion"
        />
      </main>
    </section>
  </div>
</template>
