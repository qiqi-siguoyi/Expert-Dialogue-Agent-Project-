<script setup lang="ts">
import hljs from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import css from "highlight.js/lib/languages/css";
import go from "highlight.js/lib/languages/go";
import java from "highlight.js/lib/languages/java";
import javascript from "highlight.js/lib/languages/javascript";
import json from "highlight.js/lib/languages/json";
import python from "highlight.js/lib/languages/python";
import sql from "highlight.js/lib/languages/sql";
import typescript from "highlight.js/lib/languages/typescript";
import xml from "highlight.js/lib/languages/xml";
import MarkdownIt from "markdown-it";
import { computed, onBeforeUnmount } from "vue";

const props = defineProps<{
  content: string;
}>();

hljs.registerLanguage("bash", bash);
hljs.registerLanguage("css", css);
hljs.registerLanguage("go", go);
hljs.registerLanguage("html", xml);
hljs.registerLanguage("java", java);
hljs.registerLanguage("javascript", javascript);
hljs.registerLanguage("js", javascript);
hljs.registerLanguage("json", json);
hljs.registerLanguage("python", python);
hljs.registerLanguage("sql", sql);
hljs.registerLanguage("typescript", typescript);
hljs.registerLanguage("ts", typescript);
hljs.registerLanguage("xml", xml);

const markdown = new MarkdownIt({
  html: false,
  breaks: true,
  linkify: true,
  typographer: true,
});

markdown.renderer.rules.link_open = (
  tokens,
  index,
  options,
  env,
  self,
) => {
  tokens[index].attrSet("target", "_blank");
  tokens[index].attrSet("rel", "noopener noreferrer");
  return self.renderToken(tokens, index, options);
};

markdown.renderer.rules.fence = (tokens, index) => {
  const token = tokens[index];
  const language =
    token.info.trim().split(/\s+/)[0]?.toLowerCase() || "text";
  let highlighted = markdown.utils.escapeHtml(token.content);
  if (language !== "text" && hljs.getLanguage(language)) {
    highlighted = hljs.highlight(token.content, {
      language,
      ignoreIllegals: true,
    }).value;
  }
  const safeLanguage = markdown.utils.escapeHtml(language);
  return `<div class="code-block"><div class="code-block-head"><span>${safeLanguage}</span><button type="button" class="code-copy">复制</button></div><pre><code class="hljs">${highlighted}</code></pre></div>`;
};

const rendered = computed(() => markdown.render(props.content));
const resetTimers = new WeakMap<Element, number>();

async function copyCode(event: MouseEvent): Promise<void> {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>(
    ".code-copy",
  );
  if (!button) return;
  const code = button
    .closest(".code-block")
    ?.querySelector("code")?.textContent;
  if (!code) return;
  try {
    await navigator.clipboard.writeText(code);
    button.textContent = "已复制";
    const existing = resetTimers.get(button);
    if (existing) window.clearTimeout(existing);
    resetTimers.set(
      button,
      window.setTimeout(() => {
        button.textContent = "复制";
      }, 1600),
    );
  } catch {
    button.textContent = "复制失败";
  }
}

onBeforeUnmount(() => {
  document
    .querySelectorAll<HTMLButtonElement>(".code-copy")
    .forEach((button) => {
      const timer = resetTimers.get(button);
      if (timer) window.clearTimeout(timer);
    });
});
</script>

<template>
  <div class="markdown-content" @click="copyCode" v-html="rendered"></div>
</template>
