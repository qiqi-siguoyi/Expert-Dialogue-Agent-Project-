<script setup lang="ts">
import { nextTick, ref, watch } from "vue";

import type { Message } from "../types/api";
import MessageBubble from "./MessageBubble.vue";

const props = defineProps<{
  messages: Message[];
  loading: boolean;
}>();

const emit = defineEmits<{
  edit: [id: string, content: string];
  regenerate: [];
}>();

const scroller = ref<HTMLElement | null>(null);
const nearBottom = ref(true);

function updateNearBottom(): void {
  const element = scroller.value;
  if (!element) return;
  nearBottom.value =
    element.scrollHeight - element.scrollTop - element.clientHeight < 96;
}

watch(
  () =>
    props.messages
      .map(
        (message) =>
          `${message.id}:${message.content.length}:${message.status}`,
      )
      .join("|"),
  async () => {
    const shouldFollow = nearBottom.value;
    await nextTick();
    if (shouldFollow && scroller.value) {
      scroller.value.scrollTo({
        top: scroller.value.scrollHeight,
        behavior: "smooth",
      });
    }
  },
);

const latestAssistantId = (): string | null => {
  for (let index = props.messages.length - 1; index >= 0; index -= 1) {
    if (props.messages[index].role === "assistant") {
      return props.messages[index].id;
    }
  }
  return null;
};

function forwardEdit(id: string, content: string): void {
  emit("edit", id, content);
}
</script>

<template>
  <div ref="scroller" class="message-scroller" @scroll.passive="updateNearBottom">
    <div v-if="loading" class="message-loading" aria-label="正在加载消息">
      <span></span><span></span><span></span>
    </div>
    <div v-else class="message-list" aria-live="polite">
      <MessageBubble
        v-for="message in messages"
        :key="message.id"
        :message="message"
        :latest-assistant="
          message.role === 'assistant' &&
          message.id === latestAssistantId()
        "
        @edit="forwardEdit"
        @regenerate="emit('regenerate')"
      />
    </div>
  </div>
</template>
