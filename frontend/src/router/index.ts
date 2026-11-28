import { createRouter, createWebHistory } from "vue-router";

import { useAuthStore } from "../stores/auth";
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
  if (auth.user && to.name === "login") {
    return { name: "chat" };
  }
  return true;
});

export default router;
