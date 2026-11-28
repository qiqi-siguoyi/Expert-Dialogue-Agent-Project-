<script setup lang="ts">
import { Bot, ChevronDown } from "lucide-vue-next";

import { useAgentStore } from "../stores/agents";

const agents = useAgentStore();
</script>

<template>
  <div v-if="agents.items.length > 1" class="agent-picker">
    <label for="agent-picker-select">
      <Bot :size="16" aria-hidden="true" />
      <span>选择 Agent</span>
      <ChevronDown :size="14" aria-hidden="true" />
    </label>
    <select
      id="agent-picker-select"
      :value="agents.selectedId"
      aria-label="选择 Agent"
      @change="
        agents.select(($event.target as HTMLSelectElement).value)
      "
    >
      <option v-for="agent in agents.items" :key="agent.id" :value="agent.id">
        {{ agent.name }}
      </option>
    </select>
    <p v-if="agents.selected?.description">
      {{ agents.selected.description }}
    </p>
  </div>
</template>
