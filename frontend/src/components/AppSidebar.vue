<script setup lang="ts">
import {
  ChevronLeft,
  ChevronsUpDown,
  MessageSquarePlus,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Search,
  Sparkles,
} from "lucide-vue-next";
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  watch,
} from "vue";
import { useRouter } from "vue-router";

import {
  groupConversations,
  useChatStore,
} from "../stores/chat";
import { useAgentStore } from "../stores/agents";
import type { Conversation } from "../types/api";
import ConfirmDialog from "./ConfirmDialog.vue";
import AgentSelector from "./AgentSelector.vue";
import ConversationItem from "./ConversationItem.vue";
import UserMenu from "./UserMenu.vue";

const props = defineProps<{
  mobileOpen: boolean;
}>();

const emit = defineEmits<{
  close: [];
  created: [id: string];
  settings: [];
}>();

const router = useRouter();
const chat = useChatStore();
const agents = useAgentStore();
const sidebar = ref<HTMLElement | null>(null);
const closeButton = ref<HTMLButtonElement | null>(null);
const deleteTarget = ref<Conversation | null>(null);
const searchTimer = ref<number | null>(null);
const collapsed = ref(false);

const groups = computed(() =>
  groupConversations(chat.conversations),
);
const deleteMessage = computed(
  () =>
    `“${deleteTarget.value?.title ?? "这段对话"}”及其消息、附件都会被永久删除。`,
);

try {
  collapsed.value =
    localStorage.getItem("xiaowei-sidebar-collapsed") === "1";
} catch {
  collapsed.value = false;
}

function toggleCollapsed(): void {
  collapsed.value = !collapsed.value;
  try {
    localStorage.setItem(
      "xiaowei-sidebar-collapsed",
      collapsed.value ? "1" : "0",
    );
  } catch {
    // Storage can be unavailable in privacy-restricted contexts.
  }
}

watch(
  () => chat.searchQuery,
  () => {
    if (searchTimer.value !== null) window.clearTimeout(searchTimer.value);
    searchTimer.value = window.setTimeout(() => {
      void chat.loadConversations(true);
    }, 250);
  },
);

watch(
  () => props.mobileOpen,
  async (open) => {
    document.body.style.overflow = open ? "hidden" : "";
    if (open) {
      await nextTick();
      closeButton.value?.focus();
    }
  },
);

async function createConversation(): Promise<void> {
  const conversation = await chat.createConversation(
    undefined,
    agents.selected?.kind === "expert" ? agents.selected.id : undefined,
  );
  agents.reset();
  emit("created", conversation.id);
  emit("close");
  await router.push(`/c/${conversation.id}`);
}

async function openConversation(id: string): Promise<void> {
  emit("close");
  await router.push(`/c/${id}`);
}

async function renameConversation(id: string, title: string): Promise<void> {
  await chat.renameConversation(id, title);
}

async function confirmDelete(): Promise<void> {
  if (!deleteTarget.value) return;
  const id = deleteTarget.value.id;
  deleteTarget.value = null;
  await chat.deleteConversation(id);
}

function onKeydown(event: KeyboardEvent): void {
  if (!props.mobileOpen) return;
  if (event.key === "Escape") {
    event.preventDefault();
    emit("close");
    return;
  }
  if (event.key !== "Tab" || !sidebar.value) return;
  const focusable = Array.from(
    sidebar.value.querySelectorAll<HTMLElement>(
      "button:not(:disabled), input:not(:disabled), [href], [tabindex]:not([tabindex='-1'])",
    ),
  );
  if (!focusable.length) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

function openSettings(): void {
  emit("settings");
  emit("close");
}

onMounted(() => {
  document.addEventListener("keydown", onKeydown);
  if (!chat.conversations.length) void chat.loadConversations();
  if (!agents.items.length) void agents.load();
});
onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKeydown);
  document.body.style.overflow = "";
  if (searchTimer.value !== null) window.clearTimeout(searchTimer.value);
});
</script>

<template>
  <div
    v-if="mobileOpen"
    class="sidebar-backdrop"
    aria-hidden="true"
    @click="emit('close')"
  ></div>
  <aside
    ref="sidebar"
    class="app-sidebar"
    :class="{ collapsed, 'mobile-open': mobileOpen }"
    :role="mobileOpen ? 'dialog' : 'navigation'"
    :aria-modal="mobileOpen ? 'true' : undefined"
    aria-label="对话导航"
  >
    <header class="sidebar-header">
      <div class="sidebar-brand">
        <span class="brand-mark sidebar-mark" aria-hidden="true">
          <Sparkles :size="19" :stroke-width="1.8" />
        </span>
        <strong>XIAOWEI</strong>
      </div>
      <button
        ref="closeButton"
        type="button"
        class="icon-button sidebar-close-mobile"
        aria-label="关闭侧栏"
        @click="emit('close')"
      >
        <ChevronLeft :size="19" />
      </button>
      <button
        type="button"
        class="icon-button sidebar-collapse"
        :aria-label="collapsed ? '展开侧栏' : '折叠侧栏'"
        :title="collapsed ? '展开侧栏' : '折叠侧栏'"
        @click="toggleCollapsed"
      >
        <PanelLeftOpen v-if="collapsed" :size="19" />
        <PanelLeftClose v-else :size="19" />
      </button>
    </header>

    <button
      type="button"
      class="new-chat-button"
      title="新建对话"
      @click="createConversation"
    >
      <Plus :size="18" />
      <span>新建对话</span>
    </button>

    <AgentSelector v-if="!collapsed" />

    <label class="sidebar-search">
      <Search :size="17" aria-hidden="true" />
      <input
        v-model="chat.searchQuery"
        type="search"
        placeholder="搜索会话"
        aria-label="搜索会话"
      />
    </label>

    <nav class="conversation-nav" aria-label="会话历史">
      <div
        v-if="chat.loadingConversations && !chat.conversations.length"
        class="sidebar-loading"
      >
        <span></span><span></span><span></span>
      </div>
      <template v-else-if="chat.conversations.length">
        <section v-for="group in groups" :key="group.label" class="history-group">
          <h2>{{ group.label }}</h2>
          <ConversationItem
            v-for="conversation in group.conversations"
            :key="conversation.id"
            :conversation="conversation"
            :active="chat.current?.id === conversation.id"
            @open="openConversation"
            @rename="renameConversation"
            @delete="deleteTarget = $event"
          />
        </section>
        <button
          v-if="chat.nextCursor"
          type="button"
          class="load-more-button"
          @click="chat.loadConversations(false)"
        >
          <ChevronsUpDown :size="15" />
          加载更多
        </button>
      </template>
      <div v-else class="sidebar-empty">
        <MessageSquarePlus :size="22" aria-hidden="true" />
        <strong>还没有对话</strong>
        <span>从一个问题开始</span>
      </div>
    </nav>

    <footer class="sidebar-footer">
      <UserMenu @open-settings="openSettings" />
    </footer>
  </aside>

  <ConfirmDialog
    :open="Boolean(deleteTarget)"
    title="删除这段对话？"
    :message="deleteMessage"
    confirm-label="删除对话"
    @cancel="deleteTarget = null"
    @confirm="confirmDelete"
  />
</template>
