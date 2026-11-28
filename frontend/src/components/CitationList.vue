<script setup lang="ts">
import { ChevronDown, FileText, Image as ImageIcon } from "lucide-vue-next";

import type { Citation } from "../types/api";

defineProps<{
  citations: Citation[];
}>();

function relevance(score: number): string {
  if (score >= 2) return "高相关";
  if (score >= 0.8) return "中相关";
  return "相关";
}
</script>

<template>
  <section class="citation-list" aria-label="参考来源">
    <h3>参考来源</h3>
    <details
      v-for="citation in citations"
      :key="`${citation.attachment_id}-${citation.ordinal}`"
      class="citation-card"
    >
      <summary>
        <span class="citation-index">[{{ citation.index }}]</span>
        <ImageIcon
          v-if="citation.kind === 'image'"
          :size="14"
          aria-hidden="true"
        />
        <FileText v-else :size="14" aria-hidden="true" />
        <span class="citation-name">{{ citation.attachment_name }}</span>
        <span class="citation-score">{{ relevance(citation.score) }}</span>
        <ChevronDown class="citation-chevron" :size="14" />
      </summary>
      <p>{{ citation.excerpt }}</p>
    </details>
  </section>
</template>
