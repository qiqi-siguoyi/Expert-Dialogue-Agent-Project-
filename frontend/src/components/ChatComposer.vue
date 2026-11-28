<script setup lang="ts">
import { ArrowUp, Paperclip, Square } from "lucide-vue-next";
import { nextTick, ref } from "vue";

import type { Attachment } from "../types/api";
import AttachmentChip from "./AttachmentChip.vue";

const props = defineProps<{
  isStreaming: boolean;
  attachments: Attachment[];
  uploadingCount: number;
}>();

const emit = defineEmits<{
  send: [content: string];
  stop: [];
  attach: [file: File];
  removeAttachment: [id: string];
}>();

const content = ref("");
const composing = ref(false);
const textarea = ref<HTMLTextAreaElement | null>(null);
const fileInput = ref<HTMLInputElement | null>(null);
const dragActive = ref(false);
let dragDepth = 0;

function resize(): void {
  const element = textarea.value;
  if (!element) return;
  element.style.height = "auto";
  element.style.height = `${Math.min(element.scrollHeight, 190)}px`;
}

async function submit(): Promise<void> {
  if (props.isStreaming) {
    emit("stop");
    return;
  }
  const value = content.value.trim();
  if (!value) return;
  emit("send", value);
  content.value = "";
  await nextTick();
  resize();
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key !== "Enter" || event.shiftKey) return;
  if (composing.value || event.isComposing) return;
  event.preventDefault();
  void submit();
}

function openFilePicker(): void {
  fileInput.value?.click();
}

function addFiles(files: FileList | null): void {
  if (!files) return;
  Array.from(files).forEach((file) => emit("attach", file));
}

function onFileInput(event: Event): void {
  const input = event.target as HTMLInputElement;
  addFiles(input.files);
  input.value = "";
}

function onDragEnter(event: DragEvent): void {
  event.preventDefault();
  dragDepth += 1;
  dragActive.value = true;
}

function onDragLeave(event: DragEvent): void {
  event.preventDefault();
  dragDepth = Math.max(0, dragDepth - 1);
  if (dragDepth === 0) dragActive.value = false;
}

function onDrop(event: DragEvent): void {
  event.preventDefault();
  dragDepth = 0;
  dragActive.value = false;
  addFiles(event.dataTransfer?.files ?? null);
}
</script>

<template>
  <footer
    class="composer-shell"
    @dragenter="onDragEnter"
    @dragover.prevent
    @dragleave="onDragLeave"
    @drop="onDrop"
  >
    <div
      v-if="attachments.length || uploadingCount"
      class="attachment-strip"
    >
      <AttachmentChip
        v-for="attachment in attachments"
        :key="attachment.id"
        :attachment="attachment"
        @remove="emit('removeAttachment', $event)"
      />
      <span v-if="uploadingCount" class="uploading-chip">
        正在上传 {{ uploadingCount }} 个文件…
      </span>
    </div>
    <div class="composer-card" :class="{ 'drag-over': dragActive }">
      <input
        ref="fileInput"
        class="visually-hidden"
        type="file"
        accept=".pdf,.docx,.txt,.md,.png,.jpg,.jpeg,.webp,.gif"
        multiple
        @change="onFileInput"
      />
      <div class="attachment-mount">
        <button
          type="button"
          class="composer-icon-button"
          aria-label="添加附件"
          title="添加附件"
          @click="openFilePicker"
        >
          <Paperclip :size="18" />
        </button>
      </div>
      <textarea
        ref="textarea"
        v-model="content"
        rows="1"
        maxlength="8000"
        aria-label="向 Agent 提问"
        placeholder="给 Astra 发送消息…"
        @input="resize"
        @keydown="onKeydown"
        @compositionstart="composing = true"
        @compositionend="composing = false"
      ></textarea>
      <button
        type="button"
        class="send-button"
        :class="{ stopping: isStreaming }"
        :disabled="!isStreaming && !content.trim()"
        :aria-label="isStreaming ? '停止生成' : '发送消息'"
        @click="submit"
      >
        <Square v-if="isStreaming" :size="15" fill="currentColor" />
        <ArrowUp v-else :size="19" :stroke-width="2.2" />
      </button>
    </div>
    <span v-if="dragActive" class="drop-hint">
      松开即可添加到当前对话
    </span>
    <p class="composer-hint">
      Enter 发送 · Shift + Enter 换行
      <span>Astra 可能会犯错，请核对重要信息</span>
    </p>
  </footer>
</template>
