<script setup lang="ts">
import {
  Bot,
  Pencil,
  Plus,
  Save,
  ShieldCheck,
  UserCheck,
  X,
} from "lucide-vue-next";
import { onMounted, reactive, ref } from "vue";

import { useAdminAgentsStore } from "../stores/adminAgents";
import { useAdminResourcesStore } from "../stores/adminResources";
import { useAdminUsersStore } from "../stores/adminUsers";
import type { AdminAgent } from "../types/api";

const agents = useAdminAgentsStore();
const resources = useAdminResourcesStore();
const users = useAdminUsersStore();
const editing = ref<AdminAgent | null>(null);
const creating = ref(false);
const assigning = ref<AdminAgent | null>(null);
const saving = ref(false);
const feedback = ref("");
const form = reactive({
  name: "",
  description: "",
  systemPrompt: "",
  isEnabled: true,
  skillIds: [] as string[],
  toolIds: [] as string[],
  mcpToolIds: [] as string[],
});
const selectedUserIds = ref<string[]>([]);

function openCreate(): void {
  editing.value = null;
  creating.value = true;
  Object.assign(form, {
    name: "",
    description: "",
    systemPrompt: "",
    isEnabled: true,
    skillIds: [],
    toolIds: [],
    mcpToolIds: [],
  });
}

function openEdit(agent: AdminAgent): void {
  creating.value = false;
  editing.value = agent;
  Object.assign(form, {
    name: agent.name,
    description: agent.description,
    systemPrompt: agent.system_prompt,
    isEnabled: agent.is_enabled,
    skillIds: [...agent.skill_ids],
    toolIds: [...agent.tool_ids],
    mcpToolIds: [...agent.mcp_tool_ids],
  });
}

function closeEditor(): void {
  editing.value = null;
  creating.value = false;
}

async function saveAgent(): Promise<void> {
  saving.value = true;
  feedback.value = "";
  const payload = {
    name: form.name.trim(),
    description: form.description.trim(),
    system_prompt: form.systemPrompt.trim(),
    is_enabled: form.isEnabled,
    skill_ids: form.skillIds,
    tool_ids: form.toolIds,
    mcp_tool_ids: form.mcpToolIds,
  };
  try {
    if (creating.value) {
      await agents.create(payload);
      feedback.value = "专家 Agent 已创建。";
    } else if (editing.value) {
      await agents.update(editing.value.id, payload);
      feedback.value = "Agent 配置已更新，下一条消息立即生效。";
    }
    closeEditor();
  } finally {
    saving.value = false;
  }
}

function openAssignments(agent: AdminAgent): void {
  assigning.value = agent;
  selectedUserIds.value = [...agent.user_ids];
}

async function saveAssignments(): Promise<void> {
  if (!assigning.value) return;
  saving.value = true;
  try {
    await agents.assign(assigning.value.id, selectedUserIds.value);
    feedback.value = "用户授权已更新。";
    assigning.value = null;
  } finally {
    saving.value = false;
  }
}

function toggle(list: string[], value: string): string[] {
  return list.includes(value)
    ? list.filter((item) => item !== value)
    : [...list, value];
}

onMounted(async () => {
  await Promise.all([
    agents.load(),
    resources.loadAll(),
    users.load({ status: "active", query: "" }),
  ]);
});
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">专家 Agent</p>
        <h1>Agent 注册表</h1>
        <p>配置不会版本化；保存后的提示词、技能和工具会影响所有后续消息。</p>
      </div>
      <button type="button" class="primary-button admin-cta" @click="openCreate">
        <Plus :size="17" />
        新建专家 Agent
      </button>
    </header>

    <p v-if="agents.error || resources.error" class="form-error" role="alert">
      {{ agents.error || resources.error }}
    </p>
    <p v-if="feedback" class="form-success" role="status">{{ feedback }}</p>

    <div v-if="agents.loading" class="admin-loading">正在加载 Agent…</div>
    <div v-else class="agent-admin-grid">
      <article
        v-for="agent in agents.items"
        :key="agent.id"
        class="admin-panel agent-admin-card"
      >
        <header>
          <span class="admin-stat-icon">
            <ShieldCheck v-if="agent.kind === 'default'" :size="20" />
            <Bot v-else :size="20" />
          </span>
          <div>
            <h2>{{ agent.name }}</h2>
            <span
              class="status-pill"
              :class="agent.is_enabled ? 'status-active' : 'status-disabled'"
            >
              {{ agent.kind === "default" ? "系统默认" : "专家" }}
            </span>
          </div>
        </header>
        <p>{{ agent.description || "暂无描述" }}</p>
        <dl>
          <div><dt>授权用户</dt><dd>{{ agent.user_ids.length }}</dd></div>
          <div><dt>技能</dt><dd>{{ agent.skill_ids.length }}</dd></div>
          <div><dt>工具</dt><dd>{{ agent.tool_ids.length + agent.mcp_tool_ids.length }}</dd></div>
        </dl>
        <footer>
          <button type="button" class="secondary-button" @click="openEdit(agent)">
            <Pencil :size="15" />
            编辑配置
          </button>
          <button
            v-if="agent.kind === 'expert'"
            type="button"
            class="secondary-button"
            @click="openAssignments(agent)"
          >
            <UserCheck :size="15" />
            分配用户
          </button>
        </footer>
      </article>
    </div>

    <div
      v-if="creating || editing"
      class="admin-dialog-backdrop"
      @click.self="closeEditor"
    >
      <form
        class="admin-dialog agent-editor"
        role="dialog"
        aria-modal="true"
        aria-labelledby="agent-editor-title"
        @submit.prevent="saveAgent"
      >
        <header>
          <div>
            <p class="eyebrow">{{ creating ? "新建" : "编辑" }}</p>
            <h2 id="agent-editor-title">
              {{ creating ? "专家 Agent" : editing?.name }}
            </h2>
          </div>
          <button type="button" class="icon-button" aria-label="关闭" @click="closeEditor">
            <X :size="18" />
          </button>
        </header>
        <label class="field">
          <span>名称</span>
          <input
            v-model="form.name"
            type="text"
            maxlength="80"
            :disabled="editing?.kind === 'default'"
            required
          />
        </label>
        <label class="field">
          <span>描述</span>
          <input v-model="form.description" type="text" maxlength="2000" />
        </label>
        <label class="field">
          <span>系统提示词</span>
          <textarea v-model="form.systemPrompt" rows="7" required></textarea>
        </label>
        <label class="checkbox-line">
          <input v-model="form.isEnabled" type="checkbox" />
          保存并启用
        </label>
        <section class="resource-check-list">
          <h3>技能</h3>
          <label v-for="skill in resources.skills" :key="skill.id">
            <input
              type="checkbox"
              :checked="form.skillIds.includes(skill.id)"
              @change="form.skillIds = toggle(form.skillIds, skill.id)"
            />
            {{ skill.name }}
          </label>
          <span v-if="!resources.skills.length">暂无技能</span>
        </section>
        <section class="resource-check-list">
          <h3>内置工具</h3>
          <label v-for="tool in resources.tools" :key="tool.id">
            <input
              type="checkbox"
              :checked="form.toolIds.includes(tool.id)"
              @change="form.toolIds = toggle(form.toolIds, tool.id)"
            />
            {{ tool.display_name }}
          </label>
        </section>
        <section
          v-if="resources.mcpServers.some((server) => server.tools.length)"
          class="resource-check-list"
        >
          <h3>MCP 工具</h3>
          <label
            v-for="tool in resources.mcpServers.flatMap((server) => server.tools)"
            :key="tool.id"
          >
            <input
              type="checkbox"
              :checked="form.mcpToolIds.includes(tool.id)"
              @change="form.mcpToolIds = toggle(form.mcpToolIds, tool.id)"
            />
            {{ tool.name }}
          </label>
        </section>
        <div class="admin-dialog-actions">
          <button type="button" class="secondary-button" @click="closeEditor">取消</button>
          <button type="submit" class="primary-button" :disabled="saving">
            <Save :size="16" />
            {{ creating ? "保存并启用" : "保存配置" }}
          </button>
        </div>
      </form>
    </div>

    <div
      v-if="assigning"
      class="admin-dialog-backdrop"
      @click.self="assigning = null"
    >
      <section class="admin-dialog" role="dialog" aria-modal="true">
        <header>
          <div>
            <p class="eyebrow">用户授权</p>
            <h2>{{ assigning.name }}</h2>
          </div>
          <button type="button" class="icon-button" aria-label="关闭" @click="assigning = null">
            <X :size="18" />
          </button>
        </header>
        <div class="assignment-list">
          <label v-for="user in users.items" :key="user.id">
            <input
              v-model="selectedUserIds"
              type="checkbox"
              :value="user.id"
            />
            <span>{{ user.email }}</span>
            <small>{{ user.display_name }}</small>
          </label>
        </div>
        <div class="admin-dialog-actions">
          <button type="button" class="secondary-button" @click="assigning = null">取消</button>
          <button type="button" class="primary-button" @click="saveAssignments">
            确认分配
          </button>
        </div>
      </section>
    </div>
  </section>
</template>
