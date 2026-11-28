<script setup lang="ts">
import { ArrowUp, Paperclip, Square } from "lucide-vue-next";
import { nextTick, ref } from "vue";

const props = defineProps<{
  isStreaming: boolean;
}>();

const emit = defineEmits<{
  send: [content: string];
  stop: [];
}>();

const content = ref("");
const composing = ref(false);
const textarea = ref<HTMLTextAreaElement | null>(null);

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
</script>

<template>
  <footer class="composer-shell">
    <div class="composer-card">
      <div class="attachment-mount">
        <button
          type="button"
          class="composer-icon-button"
          aria-label="添加附件"
          title="添加附件"
          disabled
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
    <p class="composer-hint">
      Enter 发送 · Shift + Enter 换行
      <span>Astra 可能会犯错，请核对重要信息</span>
    </p>
  </footer>
</template>
