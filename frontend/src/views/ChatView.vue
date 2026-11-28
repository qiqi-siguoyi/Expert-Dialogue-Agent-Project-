<script setup lang="ts">
import { Menu, Sparkles } from "lucide-vue-next";
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import AppSidebar from "../components/AppSidebar.vue";
import ChatComposer from "../components/ChatComposer.vue";
import ConversationQuota from "../components/ConversationQuota.vue";
import MessageList from "../components/MessageList.vue";
import SceneryBackdrop from "../components/SceneryBackdrop.vue";
import SettingsDialog from "../components/SettingsDialog.vue";
import ToolActivity from "../components/ToolActivity.vue";
import ToolConfirmationDialog from "../components/ToolConfirmationDialog.vue";
import WelcomeScreen from "../components/WelcomeScreen.vue";
import { useAuthStore } from "../stores/auth";
import { useAgentStore } from "../stores/agents";
import { useChatStore } from "../stores/chat";

const auth = useAuthStore();
const agents = useAgentStore();
const chat = useChatStore();
const route = useRoute();
const router = useRouter();
const mobileSidebarOpen = ref(false);
const settingsOpen = ref(false);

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
const currentAgentName = computed(
  () =>
    agents.items.find((agent) => agent.id === chat.current?.agent_id)?.name ??
    "琦琦",
);

watch(
  () => route.params.conversationId,
  async (value) => {
    const id = typeof value === "string" ? value : null;
    if (!id) {
      chat.clearCurrent();
      return;
    }
    if (
      chat.current?.id === id &&
      (chat.messages.length > 0 || chat.isStreaming)
    ) {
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
  await chat.sendMessage(
    prompt,
    agents.selected?.kind === "expert" ? agents.selected.id : undefined,
  );
}

async function sendMessage(content: string): Promise<void> {
  await chat.sendMessage(
    content,
    agents.selected?.kind === "expert" ? agents.selected.id : undefined,
  );
}

async function attachFile(file: File): Promise<void> {
  await chat.uploadAttachment(file);
}
</script>

<template>
  <div class="workspace-shell">
    <SceneryBackdrop variant="chat" />
    <AppSidebar
      :mobile-open="mobileSidebarOpen"
      @close="mobileSidebarOpen = false"
      @created="mobileSidebarOpen = false"
      @settings="settingsOpen = true"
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
        <ConversationQuota
          v-if="chat.current"
          :conversation-id="chat.current.id"
        />
        <span class="topbar-brand">
          <Sparkles :size="16" aria-hidden="true" />
          {{ currentAgentName }}
        </span>
      </header>

      <main
        class="chat-stage"
        :class="{ 'has-messages': chat.messages.length > 0 }"
      >
        <MessageList
          v-if="chat.messages.length > 0 || chat.loadingMessages"
          :messages="chat.messages"
          :loading="chat.loadingMessages"
          @edit="chat.editMessage"
          @regenerate="chat.regenerateLast"
        />
        <WelcomeScreen
          v-else
          :display-name="auth.user?.display_name ?? '你'"
          :suggestions="suggestions"
          @select="startSuggestion"
        />
      </main>

      <div v-if="chat.lastStreamError" class="stream-error" role="alert">
        <span>{{ chat.lastStreamError }}</span>
        <button
          v-if="chat.lastStreamRetryable"
          type="button"
          @click="chat.regenerateLast"
        >
          重试
        </button>
      </div>

      <ToolActivity
        v-if="chat.toolActivities.length"
        :activities="chat.toolActivities"
      />

      <div
        v-if="chat.agentUnavailableReason"
        class="agent-unavailable-notice"
        role="status"
      >
        <strong>当前 Agent 不可用</strong>
        <span>{{ chat.agentUnavailableReason }}</span>
        <small>消息历史仍可查看，请由管理员重新启用或恢复授权。</small>
      </div>

      <ChatComposer
        v-if="!chat.agentUnavailableReason"
        :is-streaming="chat.isStreaming"
        :attachments="chat.activeAttachments"
        :uploading-count="chat.uploadingCount"
        @send="sendMessage"
        @stop="chat.stopStreaming"
        @attach="attachFile"
        @remove-attachment="chat.deleteAttachment"
      />
    </section>
    <SettingsDialog
      :open="settingsOpen"
      @close="settingsOpen = false"
    />
    <ToolConfirmationDialog
      :confirmation="chat.toolConfirmation"
      @approve="chat.respondToolConfirmation(true)"
      @deny="chat.respondToolConfirmation(false)"
    />
  </div>
</template>
