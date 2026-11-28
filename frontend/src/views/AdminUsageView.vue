<script setup lang="ts">
import { Activity, ArrowDownToLine, Coins, Search, UsersRound } from "lucide-vue-next";
import { computed, onMounted, reactive } from "vue";

import { useAdminUsageStore } from "../stores/adminUsage";

const store = useAdminUsageStore();
const conversationForm = reactive({
  id: "",
  limit: 500000,
});
const maxDay = computed(() =>
  Math.max(1, ...(store.summary?.by_day.map((item) => item.total_tokens) ?? [])),
);
const purposeLabels: Record<string, string> = {
  chat: "对话",
  regenerate: "重新生成",
  memory_summary: "记忆摘要",
  tool: "工具调用",
};

function formatTokens(value: number): string {
  return value >= 1000 ? `${(value / 1000).toFixed(1)}K` : String(value);
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

async function reload(): Promise<void> {
  await Promise.all([store.loadSummary(), store.loadEvents()]);
}

async function loadConversation(): Promise<void> {
  const id = conversationForm.id.trim();
  if (!id) return;
  await store.loadConversation(id);
  if (store.conversationUsage) {
    conversationForm.limit = store.conversationUsage.token_limit;
  }
}

async function applyLimit(): Promise<void> {
  await store.setConversationLimit(
    conversationForm.id.trim(),
    conversationForm.limit,
  );
}

onMounted(reload);
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">Token 账本</p>
        <h1>模型用量</h1>
        <p>按用户、Agent、用途与日期追踪所有真实和估算消耗。</p>
      </div>
      <div class="admin-inline-filters">
        <label class="admin-select">
          <span>时间范围</span>
          <select v-model.number="store.days" @change="reload">
            <option :value="7">最近 7 天</option>
            <option :value="30">最近 30 天</option>
            <option :value="90">最近 90 天</option>
          </select>
        </label>
        <label class="admin-select">
          <span>用途</span>
          <select
            v-model="store.purpose"
            @change="store.loadEvents()"
          >
            <option value="">全部用途</option>
            <option value="chat">对话</option>
            <option value="regenerate">重新生成</option>
            <option value="memory_summary">记忆摘要</option>
            <option value="tool">工具调用</option>
          </select>
        </label>
      </div>
    </header>

    <p v-if="store.error" class="form-error" role="alert">{{ store.error }}</p>
    <div v-if="store.summary" class="admin-stat-grid admin-stat-grid--usage">
      <article class="admin-stat-card">
        <span class="admin-stat-icon"><Coins :size="20" /></span>
        <strong>{{ formatTokens(store.summary.total_tokens) }}</strong>
        <span>总 Tokens</span>
        <small>输入 {{ formatTokens(store.summary.input_tokens) }} · 输出 {{ formatTokens(store.summary.output_tokens) }}</small>
      </article>
      <article class="admin-stat-card">
        <span class="admin-stat-icon"><Activity :size="20" /></span>
        <strong>{{ store.summary.event_count }}</strong>
        <span>模型调用</span>
        <small>最近 {{ store.summary.days }} 天账本事件</small>
      </article>
      <article class="admin-stat-card">
        <span class="admin-stat-icon"><UsersRound :size="20" /></span>
        <strong>{{ store.summary.by_user.length }}</strong>
        <span>活跃用户</span>
        <small>{{ store.summary.by_agent.length }} 个 Agent 产生消耗</small>
      </article>
    </div>

    <section v-if="store.summary" class="admin-panel usage-chart-panel">
      <div class="admin-panel-heading">
        <span class="admin-stat-icon"><ArrowDownToLine :size="20" /></span>
        <div>
          <h2>每日消耗</h2>
          <p>柱高按本范围内最高单日用量归一化。</p>
        </div>
      </div>
      <div class="usage-bars">
        <div
          v-for="day in store.summary.by_day"
          :key="day.label"
          class="usage-bar"
          :title="`${day.label}: ${day.total_tokens} Tokens`"
        >
          <span
            :style="{
              height: `${Math.max(4, (day.total_tokens / maxDay) * 100)}%`,
            }"
          ></span>
          <small>{{ day.label.slice(5) }}</small>
        </div>
        <p v-if="!store.summary.by_day.length">暂无用量记录</p>
      </div>
    </section>

    <section class="admin-panel usage-section">
      <div class="admin-panel-heading">
        <div>
          <h2>用量明细</h2>
          <p>不包含上游请求和响应正文。</p>
        </div>
      </div>
      <div class="admin-table-wrap">
        <table class="admin-table">
          <thead>
            <tr>
              <th>时间</th>
              <th>用户</th>
              <th>用途</th>
              <th>输入</th>
              <th>输出</th>
              <th>总计</th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!store.events.length">
              <td colspan="7" class="admin-table-empty">暂无用量明细</td>
            </tr>
            <tr v-for="event in store.events" :key="event.id">
              <td>{{ formatDate(event.created_at) }}</td>
              <td>{{ event.user_name }}</td>
              <td>{{ purposeLabels[event.purpose] ?? event.purpose }}</td>
              <td>{{ event.input_tokens }}</td>
              <td>{{ event.output_tokens }}</td>
              <td>
                {{ event.total_tokens }}
                <small v-if="event.estimated">（估算）</small>
              </td>
              <td>{{ event.status }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <button
        v-if="store.nextCursor"
        type="button"
        class="secondary-button admin-load-more"
        @click="store.loadEvents(true)"
      >
        加载更多
      </button>
    </section>

    <section class="admin-panel usage-section">
      <div class="admin-panel-heading">
        <div>
          <h2>单会话额度覆盖</h2>
          <p>降低到已用额度以下也会保存，后续调用将被阻断，直到再次提高额度。</p>
        </div>
      </div>
      <div class="conversation-limit-form">
        <label class="field">
          <span>会话 ID</span>
          <input v-model="conversationForm.id" type="text" />
        </label>
        <button type="button" class="secondary-button" @click="loadConversation">
          <Search :size="16" />
          查询
        </button>
        <label v-if="store.conversationUsage" class="field">
          <span>额度上限</span>
          <input
            v-model.number="conversationForm.limit"
            type="number"
            min="1"
          />
        </label>
        <button
          v-if="store.conversationUsage"
          type="button"
          class="primary-button"
          @click="applyLimit"
        >
          保存额度
        </button>
      </div>
      <p v-if="store.conversationUsage" class="usage-conversation-summary">
        已用 {{ store.conversationUsage.used_total_tokens }} ·
        剩余 {{ store.conversationUsage.remaining_tokens }} ·
        预留 {{ store.conversationUsage.reserved_tokens }}
      </p>
    </section>
  </section>
</template>
