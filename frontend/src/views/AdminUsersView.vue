<script setup lang="ts">
import {
  Check,
  ChevronDown,
  CircleSlash2,
  RotateCcw,
  Search,
  X,
} from "lucide-vue-next";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

import { useAdminUsersStore } from "../stores/adminUsers";
import { useAuthStore } from "../stores/auth";
import type { AdminUser, UserStatus } from "../types/api";

const store = useAdminUsersStore();
const auth = useAuthStore();
const route = useRoute();
const workingId = ref<string | null>(null);
const feedback = ref("");
const rejectTarget = ref<AdminUser | null>(null);
const rejectReason = ref("");
let searchTimer: number | null = null;

const tabs: { value: UserStatus | ""; label: string }[] = [
  { value: "", label: "全部" },
  { value: "pending", label: "待审批" },
  { value: "active", label: "已启用" },
  { value: "rejected", label: "已退回" },
  { value: "disabled", label: "已停用" },
];

const initialStatus = computed<UserStatus | "">(() => {
  const status = route.meta.initialStatus;
  return typeof status === "string"
    ? (status as UserStatus)
    : "";
});

const statusLabels: Record<UserStatus, string> = {
  pending: "待审批",
  active: "已启用",
  rejected: "已退回",
  disabled: "已停用",
};

function formatDate(value: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

async function setStatus(status: UserStatus | ""): Promise<void> {
  await store.load({ status, query: store.query });
}

function onSearch(): void {
  if (searchTimer !== null) window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(() => {
    void store.load({ status: store.status, query: store.query });
  }, 250);
}

async function runAction(
  user: AdminUser,
  action: "approve" | "reject" | "disable" | "enable",
  reason?: string,
): Promise<void> {
  if (
    action === "disable" &&
    !window.confirm(
      `停用 ${user.display_name}？该账号现有登录状态将立即失效。`,
    )
  ) {
    return;
  }
  workingId.value = user.id;
  feedback.value = "";
  try {
    if (action === "reject") {
      await store.reject(user.id, reason ?? "");
    } else {
      await store[action](user.id);
    }
    feedback.value = "操作已记录到审计日志。";
  } catch {
    feedback.value = "";
  } finally {
    workingId.value = null;
  }
}

function openReject(user: AdminUser): void {
  rejectTarget.value = user;
  rejectReason.value = "";
}

async function confirmReject(): Promise<void> {
  if (!rejectTarget.value || !rejectReason.value.trim()) return;
  const target = rejectTarget.value;
  const reason = rejectReason.value.trim();
  rejectTarget.value = null;
  await runAction(target, "reject", reason);
}

watch(
  () => route.fullPath,
  async () => {
    await store.load({
      status: initialStatus.value,
      query: "",
    });
  },
  { immediate: true },
);

onMounted(() => {
  document.addEventListener("keydown", onKeydown);
});

onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKeydown);
  if (searchTimer !== null) window.clearTimeout(searchTimer);
});

function onKeydown(event: KeyboardEvent): void {
  if (event.key === "Escape" && rejectTarget.value) {
    rejectTarget.value = null;
  }
}
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">成员与权限</p>
        <h1>{{ store.status === "pending" ? "注册审批" : "用户管理" }}</h1>
        <p>状态变化会立即生效，并写入不可篡改视角的审计记录。</p>
      </div>
      <span class="admin-count">{{ store.total }} 个账号</span>
    </header>

    <div class="admin-toolbar">
      <div class="admin-tabs" role="tablist" aria-label="按状态筛选用户">
        <button
          v-for="tab in tabs"
          :key="tab.value || 'all'"
          type="button"
          role="tab"
          :aria-selected="store.status === tab.value"
          :class="{ active: store.status === tab.value }"
          @click="setStatus(tab.value)"
        >
          {{ tab.label }}
        </button>
      </div>
      <label class="admin-search">
        <Search :size="17" aria-hidden="true" />
        <input
          v-model="store.query"
          type="search"
          placeholder="搜索邮箱或昵称"
          aria-label="搜索用户"
          @input="onSearch"
        />
      </label>
    </div>

    <p v-if="feedback" class="admin-feedback" role="status">
      {{ feedback }}
    </p>
    <p v-if="store.error" class="form-error" role="alert">
      {{ store.error }}
    </p>

    <div class="admin-table-wrap">
      <table class="admin-table">
        <thead>
          <tr>
            <th>用户</th>
            <th>状态</th>
            <th>角色</th>
            <th>注册时间</th>
            <th>最近登录</th>
            <th><span class="sr-only">操作</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="store.loading && !store.items.length">
            <td colspan="6" class="admin-table-empty">正在加载用户…</td>
          </tr>
          <tr v-else-if="!store.items.length">
            <td colspan="6" class="admin-table-empty">
              当前筛选条件下没有用户
            </td>
          </tr>
          <tr v-for="user in store.items" :key="user.id">
            <td>
              <div class="admin-user-cell">
                <span class="user-avatar">{{
                  user.display_name.slice(0, 2)
                }}</span>
                <span>
                  <strong>{{ user.display_name }}</strong>
                  <small>{{ user.email }}</small>
                  <small v-if="user.status_reason" class="status-reason">
                    {{ user.status_reason }}
                  </small>
                </span>
              </div>
            </td>
            <td>
              <span class="status-pill" :class="`status-${user.status}`">
                {{ statusLabels[user.status] }}
              </span>
            </td>
            <td>{{ user.role === "admin" ? "管理员" : "用户" }}</td>
            <td>{{ formatDate(user.created_at) }}</td>
            <td>{{ formatDate(user.last_login_at) }}</td>
            <td>
              <div class="admin-row-actions">
                <button
                  v-if="user.status === 'pending'"
                  type="button"
                  class="table-action approve"
                  :disabled="workingId === user.id"
                  @click="runAction(user, 'approve')"
                >
                  <Check :size="15" />
                  批准
                </button>
                <button
                  v-if="user.status === 'pending'"
                  type="button"
                  class="table-action reject"
                  :disabled="workingId === user.id"
                  @click="openReject(user)"
                >
                  <X :size="15" />
                  退回
                </button>
                <button
                  v-if="user.status === 'active' && user.id !== auth.user?.id"
                  type="button"
                  class="table-action reject"
                  :disabled="workingId === user.id"
                  @click="runAction(user, 'disable')"
                >
                  <CircleSlash2 :size="15" />
                  停用
                </button>
                <button
                  v-if="user.status === 'disabled'"
                  type="button"
                  class="table-action approve"
                  :disabled="workingId === user.id"
                  @click="runAction(user, 'enable')"
                >
                  <RotateCcw :size="15" />
                  启用
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <button
      v-if="store.nextCursor"
      type="button"
      class="secondary-button admin-load-more"
      :disabled="store.loading"
      @click="store.loadMore"
    >
      {{ store.loading ? "正在加载…" : "加载更多" }}
      <ChevronDown :size="16" />
    </button>

    <div
      v-if="rejectTarget"
      class="admin-dialog-backdrop"
      @click.self="rejectTarget = null"
    >
      <section
        class="admin-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="reject-title"
      >
        <header>
          <div>
            <p class="eyebrow">退回申请</p>
            <h2 id="reject-title">{{ rejectTarget.display_name }}</h2>
          </div>
          <button
            type="button"
            class="icon-button"
            aria-label="关闭退回申请对话框"
            @click="rejectTarget = null"
          >
            <X :size="18" />
          </button>
        </header>
        <p>退回归因会展示给申请人，并记录在审计日志中。</p>
        <label class="field">
          <span>退回原因</span>
          <textarea
            v-model="rejectReason"
            rows="4"
            maxlength="500"
            placeholder="例如：注册资料不完整，请补充姓名"
          ></textarea>
        </label>
        <div class="admin-dialog-actions">
          <button
            type="button"
            class="secondary-button"
            @click="rejectTarget = null"
          >
            取消
          </button>
          <button
            type="button"
            class="primary-button"
            :disabled="!rejectReason.trim()"
            @click="confirmReject"
          >
            确认退回
          </button>
        </div>
      </section>
    </div>
  </section>
</template>
