<script setup lang="ts">
import { ChevronDown, ScrollText } from "lucide-vue-next";
import { onMounted } from "vue";

import { useAdminAuditStore } from "../stores/adminAudit";

const store = useAdminAuditStore();
const actions = [
  { value: "", label: "全部操作" },
  { value: "user_approved", label: "批准用户" },
  { value: "user_rejected", label: "退回申请" },
  { value: "user_disabled", label: "停用账号" },
  { value: "user_enabled", label: "启用账号" },
];
const actionLabels = Object.fromEntries(
  actions.filter((item) => item.value).map((item) => [item.value, item.label]),
);

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "medium",
    timeStyle: "medium",
  }).format(new Date(value));
}

onMounted(() => store.load());
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">可追溯操作</p>
        <h1>审计日志</h1>
        <p>查看管理员操作、目标账号、来源与状态变化摘要。</p>
      </div>
      <label class="admin-select">
        <span>操作类型</span>
        <select
          v-model="store.action"
          @change="store.load({ action: store.action })"
        >
          <option
            v-for="action in actions"
            :key="action.value"
            :value="action.value"
          >
            {{ action.label }}
          </option>
        </select>
      </label>
    </header>

    <p v-if="store.error" class="form-error" role="alert">
      {{ store.error }}
    </p>
    <div v-if="store.loading && !store.items.length" class="admin-loading">
      正在读取审计日志…
    </div>
    <div v-else-if="!store.items.length" class="admin-empty-state">
      <ScrollText :size="28" aria-hidden="true" />
      <strong>暂无审计记录</strong>
      <span>批准、退回、停用和启用操作会自动记录在这里。</span>
    </div>
    <div v-else class="audit-list">
      <article v-for="log in store.items" :key="log.id" class="audit-item">
        <span class="audit-dot" aria-hidden="true"></span>
        <div class="audit-item-main">
          <div class="audit-item-heading">
            <strong>{{ actionLabels[log.action] ?? log.action }}</strong>
            <time :datetime="log.created_at">{{ formatDate(log.created_at) }}</time>
          </div>
          <p>
            {{ log.actor_display_name ?? "系统/已删除账号" }}
            对目标 <code>{{ log.target_id.slice(0, 8) }}</code> 执行了操作。
          </p>
          <details>
            <summary>
              查看变更摘要
              <ChevronDown :size="14" />
            </summary>
            <pre>{{ JSON.stringify(log.change_summary, null, 2) }}</pre>
            <small>来源 IP：{{ log.source_ip ?? "未知" }}</small>
          </details>
        </div>
      </article>
    </div>
    <button
      v-if="store.nextCursor"
      type="button"
      class="secondary-button admin-load-more"
      :disabled="store.loading"
      @click="store.load({ append: true })"
    >
      {{ store.loading ? "正在加载…" : "加载更多" }}
      <ChevronDown :size="16" />
    </button>
  </section>
</template>
