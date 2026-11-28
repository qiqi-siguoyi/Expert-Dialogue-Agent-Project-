<script setup lang="ts">
import { Pencil, Plus, Save, X } from "lucide-vue-next";
import { onMounted, reactive, ref } from "vue";

import { useAdminResourcesStore } from "../stores/adminResources";
import type { AdminSkill } from "../types/api";

const store = useAdminResourcesStore();
const editing = ref<AdminSkill | null>(null);
const open = ref(false);
const form = reactive({
  name: "",
  description: "",
  instructions: "",
  isEnabled: true,
});

function edit(skill?: AdminSkill): void {
  editing.value = skill ?? null;
  open.value = true;
  Object.assign(form, {
    name: skill?.name ?? "",
    description: skill?.description ?? "",
    instructions: skill?.instructions ?? "",
    isEnabled: skill?.is_enabled ?? true,
  });
}

async function save(): Promise<void> {
  await store.saveSkill(editing.value?.id ?? null, {
    name: form.name.trim(),
    description: form.description.trim(),
    instructions: form.instructions,
    is_enabled: form.isEnabled,
  });
  open.value = false;
}

onMounted(store.loadAll);
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">按需加载</p>
        <h1>Markdown 技能</h1>
        <p>技能只保存指令文本，由 Agent 通过 load_skill 工具按需加载。</p>
      </div>
      <button type="button" class="primary-button admin-cta" @click="edit()">
        <Plus :size="16" />
        新建技能
      </button>
    </header>
    <p v-if="store.error" class="form-error" role="alert">{{ store.error }}</p>
    <div class="admin-panel skill-list">
      <article v-for="skill in store.skills" :key="skill.id">
        <div>
          <h2>{{ skill.name }}</h2>
          <p>{{ skill.description }}</p>
          <small>{{ skill.instructions.length }} 字符 · {{ skill.is_enabled ? "已启用" : "已停用" }}</small>
        </div>
        <button type="button" class="secondary-button" @click="edit(skill)">
          <Pencil :size="15" />
          编辑
        </button>
      </article>
      <p v-if="!store.skills.length" class="admin-table-empty">还没有技能</p>
    </div>
    <div v-if="open" class="admin-dialog-backdrop" @click.self="open = false">
      <form class="admin-dialog agent-editor" @submit.prevent="save">
        <header>
          <div>
            <p class="eyebrow">技能指令</p>
            <h2>{{ editing ? "编辑技能" : "新建技能" }}</h2>
          </div>
          <button type="button" class="icon-button" aria-label="关闭" @click="open = false">
            <X :size="18" />
          </button>
        </header>
        <label class="field">
          <span>名称</span>
          <input v-model="form.name" required maxlength="100" />
        </label>
        <label class="field">
          <span>描述</span>
          <input v-model="form.description" maxlength="2000" />
        </label>
        <label class="field">
          <span>Markdown 指令</span>
          <textarea v-model="form.instructions" rows="12" required></textarea>
        </label>
        <label class="checkbox-line">
          <input v-model="form.isEnabled" type="checkbox" />
          启用技能
        </label>
        <div class="admin-dialog-actions">
          <button type="button" class="secondary-button" @click="open = false">取消</button>
          <button type="submit" class="primary-button">
            <Save :size="16" />
            保存技能
          </button>
        </div>
      </form>
    </div>
  </section>
</template>
