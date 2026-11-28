<script setup lang="ts">
import {
  ArrowRight,
  CircleCheckBig,
  Clock3,
  ShieldOff,
  UserRoundX,
  UsersRound,
} from "lucide-vue-next";
import { onMounted, ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type { AdminUserList } from "../types/api";

const loading = ref(true);
const error = ref("");
const counts = ref({
  total: 0,
  pending: 0,
  active: 0,
  rejected: 0,
  disabled: 0,
});

const cards = [
  {
    key: "pending" as const,
    label: "等待审批",
    description: "需要管理员处理的新申请",
    icon: Clock3,
    to: "/admin/registrations",
  },
  {
    key: "active" as const,
    label: "已启用用户",
    description: "当前可访问业务功能",
    icon: CircleCheckBig,
    to: "/admin/users",
  },
  {
    key: "rejected" as const,
    label: "已退回申请",
    description: "可修改资料后重新提交",
    icon: UserRoundX,
    to: "/admin/users",
  },
  {
    key: "disabled" as const,
    label: "已停用账号",
    description: "所有现有业务会话均已阻断",
    icon: ShieldOff,
    to: "/admin/users",
  },
];

async function loadOverview(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const states = ["pending", "active", "rejected", "disabled"] as const;
    const [all, ...groups] = await Promise.all([
      apiRequest<AdminUserList>("/api/admin/users?limit=1"),
      ...states.map((status) =>
        apiRequest<AdminUserList>(
          `/api/admin/users?status=${status}&limit=1`,
        ),
      ),
    ]);
    counts.value.total = all.total;
    states.forEach((status, index) => {
      counts.value[status] = groups[index].total;
    });
  } catch (caught) {
    error.value =
      caught instanceof ApiError
        ? caught.message
        : "运营数据加载失败，请稍后重试。";
  } finally {
    loading.value = false;
  }
}

onMounted(loadOverview);
</script>

<template>
  <section class="admin-page">
    <header class="admin-page-header">
      <div>
        <p class="eyebrow">今日状态</p>
        <h1>草原上的秩序，一目了然</h1>
        <p>审批新成员、维护账号状态，并随时回看每项管理操作。</p>
      </div>
      <RouterLink to="/admin/registrations" class="primary-button admin-cta">
        处理注册申请
        <ArrowRight :size="17" />
      </RouterLink>
    </header>

    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div v-if="loading" class="admin-loading" role="status">
      正在读取运营数据…
    </div>
    <div v-else class="admin-stat-grid">
      <RouterLink
        v-for="card in cards"
        :key="card.key"
        :to="card.to"
        class="admin-stat-card"
      >
        <span class="admin-stat-icon">
          <component :is="card.icon" :size="21" />
        </span>
        <strong>{{ counts[card.key] }}</strong>
        <span>{{ card.label }}</span>
        <small>{{ card.description }}</small>
      </RouterLink>
    </div>

    <section class="admin-panel admin-overview-note">
      <div class="admin-panel-heading">
        <span class="admin-stat-icon">
          <UsersRound :size="20" />
        </span>
        <div>
          <h2>身份与权限边界</h2>
          <p>系统当前共有 {{ counts.total }} 个账号。</p>
        </div>
      </div>
      <p>
        注册成功后不会自动获得登录会话。只有状态为“已启用”的用户才能访问对话、附件和其他业务 API；停用会立即影响现有会话。
      </p>
    </section>
  </section>
</template>
