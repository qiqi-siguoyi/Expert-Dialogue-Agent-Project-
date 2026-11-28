<script setup lang="ts">
import {
  Check,
  Copy,
  Pencil,
  RotateCcw,
  Sparkles,
  X,
} from "lucide-vue-next";
import { nextTick, ref } from "vue";

import type { Message } from "../types/api";
import CitationList from "./CitationList.vue";
import MarkdownContent from "./MarkdownContent.vue";
import TypingIndicator from "./TypingIndicator.vue";

const props = defineProps<{
  message: Message;
  latestAssistant: boolean;
}>();

const emit = defineEmits<{
  edit: [id: string, content: string];
  regenerate: [];
}>();

const editing = ref(false);
const draft = ref("");
const copied = ref(false);
const editor = ref<HTMLTextAreaElement | null>(null);

async function startEditing(): Promise<void> {
  draft.value = props.message.content;
  editing.value = true;
  await nextTick();
  editor.value?.focus();
}

function saveEdit(): void {
  const content = draft.value.trim();
  if (content && content !== props.message.content) {
    emit("edit", props.message.id, content);
  }
  editing.value = false;
}

async function copyMessage(): Promise<void> {
  try {
    await navigator.clipboard.writeText(props.message.content);
    copied.value = true;
    window.setTimeout(() => {
      copied.value = false;
    }, 1400);
  } catch {
    copied.value = false;
  }
}

function failureText(): string {
  switch (props.message.error_code) {
    case "model_not_configured":
      return "尚未配置模型密钥。";
    case "model_unavailable":
      return "模型服务暂时不可用。";
    case "model_auth_failed":
      return "模型服务认证失败，请联系管理员。";
    case "conversation_quota_exhausted":
      return "本会话的 Token 额度已用尽。";
    case "agent_unavailable":
      return "当前 Agent 已停用。";
    case "agent_access_denied":
      return "当前账号已失去该 Agent 的访问权限。";
    default:
      return "回复生成未完成。";
  }
}
</script>

<template>
  <article
    class="message-row"
    :class="message.role"
    :aria-busy="message.status === 'pending'"
  >
    <span v-if="message.role === 'assistant'" class="assistant-avatar">
      <Sparkles :size="17" :stroke-width="1.8" aria-hidden="true" />
    </span>
    <div class="message-column">
      <div class="message-body">
        <template v-if="message.role === 'assistant'">
          <TypingIndicator
            v-if="message.status === 'pending' && !message.content"
          />
          <MarkdownContent
            v-else-if="message.content"
            :content="message.content"
          />
          <CitationList
            v-if="
              message.citations.length &&
              message.status !== 'pending'
            "
            :citations="message.citations"
          />
          <p v-if="message.status === 'failed'" class="message-failure">
            {{ failureText() }}
          </p>
          <span
            v-if="message.status === 'stopped'"
            class="message-stopped"
          >
            已停止生成
          </span>
        </template>

        <template v-else>
          <div v-if="editing" class="message-editor">
            <textarea
              ref="editor"
              v-model="draft"
              rows="3"
              aria-label="编辑消息"
              @keydown.ctrl.enter.prevent="saveEdit"
              @keydown.meta.enter.prevent="saveEdit"
              @keydown.esc.prevent="editing = false"
            ></textarea>
            <div class="message-editor-actions">
              <button
                type="button"
                class="mini-action-button"
                @click="editing = false"
              >
                <X :size="14" />
                取消
              </button>
              <button
                type="button"
                class="mini-action-button primary"
                @click="saveEdit"
              >
                <Check :size="14" />
                发送修改
              </button>
            </div>
          </div>
          <p v-else class="user-message-text">{{ message.content }}</p>
        </template>
      </div>

      <div
        v-if="!editing && message.status !== 'pending'"
        class="message-actions"
      >
        <button
          v-if="message.role === 'user'"
          type="button"
          class="message-action"
          aria-label="编辑消息"
          @click="startEditing"
        >
          <Pencil :size="14" />
        </button>
        <button
          type="button"
          class="message-action"
          :aria-label="copied ? '已复制' : '复制消息'"
          @click="copyMessage"
        >
          <Check v-if="copied" :size="14" />
          <Copy v-else :size="14" />
        </button>
        <button
          v-if="message.role === 'assistant' && latestAssistant"
          type="button"
          class="message-action"
          aria-label="重新生成"
          @click="emit('regenerate')"
        >
          <RotateCcw :size="14" />
        </button>
      </div>
    </div>
  </article>
</template>
