<script setup lang="ts">
import {
  ArrowUpRight,
  FileSearch,
  Lightbulb,
  ListChecks,
  PenLine,
  Sparkles,
} from "lucide-vue-next";

export interface Suggestion {
  title: string;
  description: string;
}

defineProps<{
  displayName: string;
  suggestions: Suggestion[];
}>();

const emit = defineEmits<{
  select: [prompt: string];
}>();

const icons = [PenLine, FileSearch, ListChecks, Lightbulb];
</script>

<template>
  <section class="welcome-screen" aria-labelledby="welcome-title">
    <div class="welcome-heading">
      <span class="welcome-orb" aria-hidden="true">
        <Sparkles :size="28" :stroke-width="1.6" />
      </span>
      <p class="eyebrow">你好，{{ displayName }}</p>
      <h1 id="welcome-title">今天有什么可以帮你？</h1>
      <p>
        直接提问，或从下面选择一个起点。你也可以上传文档后围绕内容追问。
      </p>
    </div>

    <div class="suggestion-grid">
      <button
        v-for="(suggestion, index) in suggestions"
        :key="suggestion.title"
        type="button"
        class="suggestion-card"
        @click="emit('select', suggestion.title)"
      >
        <span class="suggestion-icon" aria-hidden="true">
          <component :is="icons[index % icons.length]" :size="20" />
        </span>
        <span>
          <strong>{{ suggestion.title }}</strong>
          <small>{{ suggestion.description }}</small>
        </span>
        <ArrowUpRight :size="17" aria-hidden="true" />
      </button>
    </div>
  </section>
</template>
