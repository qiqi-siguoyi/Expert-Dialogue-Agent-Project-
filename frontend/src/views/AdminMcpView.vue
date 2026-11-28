<script setup lang="ts">
import { Cable, FlaskConical, Plus, RefreshCw } from "lucide-vue-next";
import { onMounted, reactive, ref } from "vue";

import { useAdminResourcesStore } from "../stores/adminResources";
import type { AdminMcpServer } from "../types/api";

const store = useAdminResourcesStore();
const creating = ref(false);
const busyId = ref<string | null>(null);
const feedback = ref("");
const form = reactive({
  name: "",
  url: "",
  authToken: "",
  isEnabled: true,
});

async function create(): Promise<void> {
  const server = await store.createMcpServer({
    name: form.name.trim(),
    url: form.url.trim(),
    auth_token: form.authToken.trim() || null,
    is_enabled: form.isEnabled,
  });
  creating.value = false;
  form.name = "";
  form.url = "";
  form.authToken = "";
  feedback.value = `${server.name} 已添加，请先测试并发现工具。`;
}

async function test(server: AdminMcpServer): Promise<void> {
  busyId.value = server.id;
  try {
    const result = await store.testMcp(server.id);
    feedback.value = result.message;
  } finally {
    busyId.value = null;
  }
}

async function discover(server: AdminMcpServer): Promise<void> {
  busyId.value = server.id;
  try {
    const updated = await store.discoverMcp(server.id);
    feedback.value = `已发现 ${updated.tools.length} 个工具。`;
  } finally {
    busyId.value = null;
  }
}

onMounted(store.loadAll);
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">远程工具</p>
        <h1>MCP 服务</h1>
        <p>仅支持远程 Streamable HTTP；未知风险工具默认需要用户确认。</p>
      </div>
      <button type="button" class="primary-button admin-cta" @click="creating = true">
        <Plus :size="16" />
        添加 MCP 服务
      </button>
    </header>
    <p v-if="store.error" class="form-error" role="alert">{{ store.error }}</p>
    <p v-if="feedback" class="form-success" role="status">{{ feedback }}</p>
    <div class="mcp-list">
      <article v-for="server in store.mcpServers" :key="server.id" class="admin-panel mcp-card">
        <header>
          <span class="admin-stat-icon"><Cable :size="20" /></span>
          <div>
            <h2>{{ server.name }}</h2>
            <code>{{ server.url }}</code>
          </div>
          <span class="status-pill" :class="server.last_test_status === 'success' ? 'status-active' : 'status-pending'">
            {{ server.last_test_status }}
          </span>
        </header>
        <div class="admin-form-actions">
          <button type="button" class="secondary-button" :disabled="busyId === server.id" @click="test(server)">
            <FlaskConical :size="15" />
            测试连接
          </button>
          <button type="button" class="secondary-button" :disabled="busyId === server.id" @click="discover(server)">
            <RefreshCw :size="15" />
            发现工具
          </button>
        </div>
        <div v-if="server.tools.length" class="mcp-tool-list">
          <div v-for="tool in server.tools" :key="tool.id">
            <span>
              <strong>{{ tool.name }}</strong>
              <small>{{ tool.description }}</small>
            </span>
            <select
              :value="tool.risk_level"
              @change="store.updateMcpTool(tool, { risk_level: ($event.target as HTMLSelectElement).value as 'read_only' | 'side_effecting' })"
            >
              <option value="read_only">只读</option>
              <option value="side_effecting">副作用</option>
            </select>
          </div>
        </div>
      </article>
    </div>

    <div v-if="creating" class="admin-dialog-backdrop" @click.self="creating = false">
      <form class="admin-dialog" @submit.prevent="create">
        <header>
          <div>
            <p class="eyebrow">Streamable HTTP</p>
            <h2>添加 MCP 服务</h2>
          </div>
        </header>
        <label class="field">
          <span>名称</span>
          <input v-model="form.name" required />
        </label>
        <label class="field">
          <span>服务 URL</span>
          <input v-model="form.url" type="url" required placeholder="https://mcp.example.com/mcp" />
        </label>
        <label class="field">
          <span>Bearer Token（可选）</span>
          <input v-model="form.authToken" type="password" autocomplete="new-password" />
        </label>
        <div class="admin-dialog-actions">
          <button type="button" class="secondary-button" @click="creating = false">取消</button>
          <button type="submit" class="primary-button">添加服务</button>
        </div>
      </form>
    </div>
  </section>
</template>
