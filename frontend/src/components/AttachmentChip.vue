<script setup lang="ts">
import {
  CircleAlert,
  CircleCheck,
  FileText,
  Image as ImageIcon,
  LoaderCircle,
  X,
} from "lucide-vue-next";
import { computed } from "vue";

import type { Attachment } from "../types/api";

const props = defineProps<{
  attachment: Attachment;
}>();

const emit = defineEmits<{
  remove: [id: string];
}>();

const statusLabel = computed(() => {
  switch (props.attachment.status) {
    case "uploaded":
      return "等待解析";
    case "processing":
      return "正在解析";
    case "ready":
      return props.attachment.kind === "image" ? "可预览" : "可提问";
    case "failed":
      return "处理失败，请删除后重新上传";
  }
});

const contentUrl = computed(
  () => `/api/attachments/${props.attachment.id}/content`,
);
</script>

<template>
  <div
    class="attachment-chip"
    :class="[attachment.kind, attachment.status]"
  >
    <a
      v-if="attachment.kind === 'image'"
      class="attachment-thumb"
      :href="contentUrl"
      target="_blank"
      rel="noopener noreferrer"
      :aria-label="`查看图片 ${attachment.original_name}`"
    >
      <img
        :src="contentUrl"
        :alt="attachment.original_name"
        loading="lazy"
      />
    </a>
    <span v-else class="attachment-file-icon" aria-hidden="true">
      <FileText :size="18" />
    </span>
    <span class="attachment-copy">
      <strong>{{ attachment.original_name }}</strong>
      <small>
        <LoaderCircle
          v-if="attachment.status === 'processing'"
          class="spin"
          :size="12"
        />
        <CircleCheck v-else-if="attachment.status === 'ready'" :size="12" />
        <CircleAlert v-else-if="attachment.status === 'failed'" :size="12" />
        <ImageIcon v-else :size="12" />
        {{ statusLabel }}
      </small>
      <span
        v-if="
          attachment.status === 'uploaded' ||
          attachment.status === 'processing'
        "
        class="attachment-progress"
        role="progressbar"
        aria-label="文档正在解析"
      ></span>
    </span>
    <button
      type="button"
      class="attachment-remove"
      :aria-label="`移除 ${attachment.original_name}`"
      @click="emit('remove', attachment.id)"
    >
      <X :size="14" />
    </button>
  </div>
</template>
