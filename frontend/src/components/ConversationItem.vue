<script setup lang="ts">
import { Check, MessageSquareText, Pencil, Trash2, X } from "lucide-vue-next";
import { nextTick, ref } from "vue";

import type { Conversation } from "../types/api";

const props = defineProps<{
  conversation: Conversation;
  active: boolean;
}>();

const emit = defineEmits<{
  open: [id: string];
  rename: [id: string, title: string];
  delete: [conversation: Conversation];
}>();

const editing = ref(false);
const draft = ref("");
const input = ref<HTMLInputElement | null>(null);

async function startEditing(): Promise<void> {
  draft.value = props.conversation.title;
  editing.value = true;
  await nextTick();
  input.value?.focus();
  input.value?.select();
}

function save(): void {
  const title = draft.value.trim();
  if (title && title !== props.conversation.title) {
    emit("rename", props.conversation.id, title);
  }
  editing.value = false;
}
</script>

<template>
  <div
    class="conversation-item"
    :class="{ active, editing }"
  >
    <MessageSquareText
      class="conversation-item-icon"
      :size="17"
      aria-hidden="true"
    />
    <form v-if="editing" class="conversation-rename" @submit.prevent="save">
      <input
        ref="input"
        v-model="draft"
        maxlength="120"
        aria-label="会话标题"
        @keydown.esc.prevent="editing = false"
      />
      <button type="submit" class="mini-icon-button" aria-label="保存标题">
        <Check :size="15" />
      </button>
      <button
        type="button"
        class="mini-icon-button"
        aria-label="取消重命名"
        @click="editing = false"
      >
        <X :size="15" />
      </button>
    </form>
    <template v-else>
      <button
        type="button"
        class="conversation-open"
        :aria-current="active ? 'page' : undefined"
        @click="emit('open', conversation.id)"
      >
        <span class="conversation-item-text">{{ conversation.title }}</span>
      </button>
      <span class="conversation-actions">
        <button
          type="button"
          class="mini-icon-button"
          :aria-label="`重命名 ${conversation.title}`"
          @click="startEditing"
        >
          <Pencil :size="14" />
        </button>
        <button
          type="button"
          class="mini-icon-button danger-hover"
          :aria-label="`删除 ${conversation.title}`"
          @click="emit('delete', conversation)"
        >
          <Trash2 :size="14" />
        </button>
      </span>
    </template>
  </div>
</template>
