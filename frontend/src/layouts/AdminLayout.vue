<script setup lang="ts">
import {
  BookOpen,
  Bot,
  BarChart3,
  Cable,
  Cpu,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  ScrollText,
  ShieldCheck,
  SlidersHorizontal,
  UserCheck,
  UsersRound,
  Wrench,
  X,
} from "lucide-vue-next";
import { onBeforeUnmount, ref, watch } from "vue";
import { RouterLink, RouterView, useRoute, useRouter } from "vue-router";

import SceneryBackdrop from "../components/SceneryBackdrop.vue";
import { useAuthStore } from "../stores/auth";

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const mobileOpen = ref(false);

const links = [
  {
    label: "运营概览",
    to: "/admin",
    icon: LayoutDashboard,
  },
  {
    label: "全部用户",
    to: "/admin/users",
    icon: UsersRound,
  },
  {
    label: "注册审批",
    to: "/admin/registrations",
    icon: UserCheck,
  },
  {
    label: "审计日志",
    to: "/admin/audit",
    icon: ScrollText,
  },
  {
    label: "模型与凭据",
    to: "/admin/model",
    icon: Cpu,
  },
  {
    label: "Token 用量",
    to: "/admin/usage",
    icon: BarChart3,
  },
  {
    label: "运行参数",
    to: "/admin/settings",
    icon: SlidersHorizontal,
  },
  {
    label: "Agent 注册表",
    to: "/admin/agents",
    icon: Bot,
  },
  {
    label: "内置工具",
    to: "/admin/tools",
    icon: Wrench,
  },
  {
    label: "Markdown 技能",
    to: "/admin/skills",
    icon: BookOpen,
  },
  {
    label: "MCP 服务",
    to: "/admin/mcp",
    icon: Cable,
  },
];

watch(
  () => route.fullPath,
  () => {
    mobileOpen.value = false;
  },
);

watch(mobileOpen, (open) => {
  document.body.style.overflow = open ? "hidden" : "";
});

async function logout(): Promise<void> {
  await auth.logout();
  await router.replace("/login");
}

onBeforeUnmount(() => {
  document.body.style.overflow = "";
});
</script>

<template>
  <div class="admin-shell">
    <SceneryBackdrop variant="admin" />
    <div
      v-if="mobileOpen"
      class="admin-nav-backdrop"
      aria-hidden="true"
      @click="mobileOpen = false"
    ></div>
    <aside
      class="admin-sidebar"
      :class="{ 'mobile-open': mobileOpen }"
      :aria-label="mobileOpen ? '管理导航对话框' : '管理导航'"
      :role="mobileOpen ? 'dialog' : 'navigation'"
      :aria-modal="mobileOpen ? 'true' : undefined"
    >
      <header class="admin-brand">
        <span class="brand-mark" aria-hidden="true">
          <ShieldCheck :size="22" />
        </span>
        <span>
          <strong>XIAOWEI</strong>
          <small>运营管理中心</small>
        </span>
        <button
          type="button"
          class="icon-button admin-mobile-close"
          aria-label="关闭管理导航"
          @click="mobileOpen = false"
        >
          <X :size="19" />
        </button>
      </header>

      <nav class="admin-nav">
        <RouterLink
          v-for="link in links"
          :key="link.to"
          :to="link.to"
          :class="{ active: route.path === link.to }"
        >
          <component :is="link.icon" :size="18" aria-hidden="true" />
          <span>{{ link.label }}</span>
        </RouterLink>
      </nav>

      <footer class="admin-sidebar-footer">
        <div class="admin-account">
          <span class="user-avatar">{{
            auth.user?.display_name.slice(0, 2)
          }}</span>
          <span>
            <strong>{{ auth.user?.display_name }}</strong>
            <small>{{ auth.user?.email }}</small>
          </span>
        </div>
        <RouterLink to="/" class="admin-footer-action">
          <MessageSquare :size="17" />
          返回对话工作台
        </RouterLink>
        <button type="button" class="admin-footer-action" @click="logout">
          <LogOut :size="17" />
          退出登录
        </button>
      </footer>
    </aside>

    <section class="admin-workspace">
      <header class="admin-topbar">
        <button
          type="button"
          class="icon-button admin-mobile-trigger"
          aria-label="打开管理导航"
          @click="mobileOpen = true"
        >
          <Menu :size="20" />
        </button>
        <div>
          <span class="eyebrow">XIAOWEI CONSOLE</span>
          <strong>管理后台</strong>
        </div>
        <span class="admin-role-badge">管理员</span>
      </header>
      <main class="admin-main">
        <RouterView />
      </main>
    </section>
  </div>
</template>
