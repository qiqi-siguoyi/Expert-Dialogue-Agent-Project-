<script setup lang="ts">
import { Wrench } from "lucide-vue-next";
import { onMounted } from "vue";

import { useAdminResourcesStore } from "../stores/adminResources";

const store = useAdminResourcesStore();
onMounted(store.loadAll);
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">服务器能力</p>
        <h1>内置工具</h1>
        <p>仅允许服务端白名单中的稳定工具标识，不执行任意代码或命令。</p>
      </div>
    </header>
    <p v-if="store.error" class="form-error" role="alert">{{ store.error }}</p>
    <div class="resource-card-grid">
      <article v-for="tool in store.tools" :key="tool.id" class="admin-panel resource-card">
        <span class="admin-stat-icon"><Wrench :size="20" /></span>
        <div>
          <h2>{{ tool.display_name }}</h2>
          <code>{{ tool.identifier }}</code>
          <p>{{ tool.description }}</p>
        </div>
        <label class="switch-line">
          <input
            type="checkbox"
            :checked="tool.is_enabled"
            @change="store.updateTool(tool.id, ($event.target as HTMLInputElement).checked)"
          />
          启用
        </label>
      </article>
    </div>
  </section>
</template>
