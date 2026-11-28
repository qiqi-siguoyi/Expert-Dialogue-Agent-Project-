import { createRouter, createWebHistory } from "vue-router";

import { useAuthStore } from "../stores/auth";
import AdminLayout from "../layouts/AdminLayout.vue";
import AdminAuditView from "../views/AdminAuditView.vue";
import AdminDashboardView from "../views/AdminDashboardView.vue";
import AdminModelView from "../views/AdminModelView.vue";
import AdminSettingsView from "../views/AdminSettingsView.vue";
import AdminUsageView from "../views/AdminUsageView.vue";
import AdminUsersView from "../views/AdminUsersView.vue";
import AuthView from "../views/AuthView.vue";
import ChatView from "../views/ChatView.vue";
import RegistrationStatusView from "../views/RegistrationStatusView.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/login",
      name: "login",
      component: AuthView,
      meta: { public: true },
    },
    {
      path: "/registration-status",
      name: "registration-status",
      component: RegistrationStatusView,
      meta: { public: true },
    },
    {
      path: "/",
      name: "chat",
      component: ChatView,
    },
    {
      path: "/c/:conversationId",
      name: "conversation",
      component: ChatView,
    },
    {
      path: "/admin",
      component: AdminLayout,
      meta: { requiresAdmin: true },
      children: [
        {
          path: "",
          name: "admin-dashboard",
          component: AdminDashboardView,
        },
        {
          path: "users",
          name: "admin-users",
          component: AdminUsersView,
        },
        {
          path: "registrations",
          name: "admin-registrations",
          component: AdminUsersView,
          meta: { initialStatus: "pending" },
        },
        {
          path: "audit",
          name: "admin-audit",
          component: AdminAuditView,
        },
        {
          path: "model",
          name: "admin-model",
          component: AdminModelView,
        },
        {
          path: "usage",
          name: "admin-usage",
          component: AdminUsageView,
        },
        {
          path: "settings",
          name: "admin-settings",
          component: AdminSettingsView,
        },
      ],
    },
    {
      path: "/:pathMatch(.*)*",
      redirect: "/",
    },
  ],
});

router.beforeEach(async (to) => {
  const auth = useAuthStore();
  if (!auth.initialized) {
    try {
      await auth.bootstrap();
    } catch {
      if (to.name !== "login") return { name: "login" };
    }
  }
  if (!auth.user && !to.meta.public) {
    return { name: "login" };
  }
  if (
    to.matched.some((record) => record.meta.requiresAdmin) &&
    auth.user?.role !== "admin"
  ) {
    return { name: "chat" };
  }
  if (auth.user && to.name === "login") {
    return { name: "chat" };
  }
  return true;
});

export default router;
