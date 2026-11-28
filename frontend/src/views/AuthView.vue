<script setup lang="ts">
import {
  ArrowRight,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  Sparkles,
  UserRound,
} from "lucide-vue-next";
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { ApiError } from "../services/api";
import { useAuthStore } from "../stores/auth";
import SceneryBackdrop from "../components/SceneryBackdrop.vue";

type Mode = "login" | "register";

const router = useRouter();
const route = useRoute();
const auth = useAuthStore();
const mode = ref<Mode>("login");
const showPassword = ref(false);
const serverError = ref("");
const registrationComplete = ref(false);
const registeredEmail = ref("");
const reapplyAvailable = ref(false);
const form = reactive({
  email: "",
  displayName: "",
  password: "",
});
const errors = reactive({
  email: "",
  displayName: "",
  password: "",
});

const isRegister = computed(() => mode.value === "register");
const redirectTarget = computed(() => {
  const value = route.query.redirect;
  if (
    typeof value !== "string" ||
    !value.startsWith("/") ||
    value.startsWith("//")
  ) {
    return "/";
  }
  return value;
});
const isAdminLogin = computed(
  () => !isRegister.value && redirectTarget.value.startsWith("/admin"),
);
const submitLabel = computed(() =>
  isRegister.value ? "创建账号" : "登录",
);

function setMode(nextMode: Mode): void {
  mode.value = nextMode;
  serverError.value = "";
  registrationComplete.value = false;
  reapplyAvailable.value = false;
  errors.displayName = "";
}

function validate(): boolean {
  errors.email = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())
    ? ""
    : "请输入有效邮箱";
  errors.displayName =
    isRegister.value && !form.displayName.trim() ? "请输入昵称" : "";
  errors.password =
    form.password.length >= 8 ? "" : "密码至少需要 8 个字符";
  return !errors.email && !errors.displayName && !errors.password;
}

async function submit(): Promise<void> {
  serverError.value = "";
  if (!validate()) return;
  try {
    if (isRegister.value) {
      const user = await auth.register(
        form.email.trim(),
        form.displayName.trim(),
        form.password,
      );
      registeredEmail.value = user.email;
      registrationComplete.value = true;
    } else {
      await auth.login(form.email.trim(), form.password);
      await router.replace(redirectTarget.value);
    }
  } catch (error) {
    if (error instanceof ApiError) {
      reapplyAvailable.value = error.code === "registration_rejected";
      serverError.value =
        error.code === "registration_pending"
          ? "账号正在等待管理员审批。"
          : error.code === "registration_rejected"
            ? `申请未通过${error.reason ? `：${error.reason}` : "，可修改资料后重新提交。"}`
            : error.code === "account_disabled"
              ? `账号已被停用${error.reason ? `：${error.reason}` : "。"}`
              : error.message;
      return;
    }
    serverError.value =
      "连接服务失败，请稍后重试";
  }
}

function openRegistrationStatus(): void {
  void router.push({
    name: "registration-status",
    query: { email: registeredEmail.value || form.email.trim() },
  });
}
</script>

<template>
  <main class="auth-shell">
    <SceneryBackdrop variant="auth" />
    <section class="auth-card" aria-labelledby="auth-title">
      <div class="auth-brand">
        <span class="brand-mark" aria-hidden="true">
          <Sparkles :size="24" :stroke-width="1.8" />
        </span>
        <span>XIAOWEI</span>
      </div>

      <div class="auth-intro">
        <p class="eyebrow">
          {{ isAdminLogin ? "管理员入口" : "专注的对话工作台" }}
        </p>
        <h1 id="auth-title">
          {{
            isRegister
              ? "开始一段新对话"
              : isAdminLogin
                ? "管理员登录"
                : "欢迎回来"
          }}
        </h1>
        <p>
          {{
            isRegister
              ? "创建账号，整理思路，并从你的文档中找到答案。"
              : isAdminLogin
                ? "使用管理员账号登录，完成后自动返回管理后台。"
              : "登录后继续你的历史对话与文档工作。"
          }}
        </p>
      </div>

      <div
        v-if="!isAdminLogin"
        class="auth-tabs"
        role="tablist"
        aria-label="账号操作"
      >
        <button
          type="button"
          role="tab"
          :aria-selected="mode === 'login'"
          :class="{ active: mode === 'login' }"
          @click="setMode('login')"
        >
          登录
        </button>
        <button
          type="button"
          role="tab"
          :aria-selected="mode === 'register'"
          :class="{ active: mode === 'register' }"
          @click="setMode('register')"
        >
          注册
        </button>
      </div>

      <div v-if="registrationComplete" class="form-success" role="status">
        <strong>申请已提交</strong>
        <p>管理员审批通过后即可登录。请使用注册邮箱查看处理状态。</p>
        <button type="button" class="secondary-button" @click="openRegistrationStatus">
          查看申请状态与重新提交
        </button>
      </div>

      <form
        v-else
        class="auth-form"
        novalidate
        @submit.prevent="submit"
      >
        <div class="field">
          <label for="auth-email">邮箱</label>
          <span class="field-control" :class="{ invalid: errors.email }">
            <Mail :size="18" aria-hidden="true" />
            <input
              id="auth-email"
              v-model="form.email"
              type="email"
              name="email"
              autocomplete="email"
              placeholder="you@example.com"
              :aria-invalid="Boolean(errors.email)"
            />
          </span>
          <small v-if="errors.email" class="field-error">
            {{ errors.email }}
          </small>
        </div>

        <div v-if="isRegister" class="field">
          <label for="auth-display-name">昵称</label>
          <span
            class="field-control"
            :class="{ invalid: errors.displayName }"
          >
            <UserRound :size="18" aria-hidden="true" />
            <input
              id="auth-display-name"
              v-model="form.displayName"
              type="text"
              name="displayName"
              autocomplete="nickname"
              maxlength="80"
              placeholder="怎么称呼你"
              :aria-invalid="Boolean(errors.displayName)"
            />
          </span>
          <small v-if="errors.displayName" class="field-error">
            {{ errors.displayName }}
          </small>
        </div>

        <div class="field">
          <label for="auth-password">密码</label>
          <span class="field-control" :class="{ invalid: errors.password }">
            <LockKeyhole :size="18" aria-hidden="true" />
            <input
              id="auth-password"
              v-model="form.password"
              :type="showPassword ? 'text' : 'password'"
              name="password"
              :autocomplete="isRegister ? 'new-password' : 'current-password'"
              placeholder="至少 8 个字符"
              :aria-invalid="Boolean(errors.password)"
            />
            <button
              type="button"
              class="icon-button field-action"
              :aria-label="showPassword ? '隐藏输入内容' : '显示输入内容'"
              @click="showPassword = !showPassword"
            >
              <EyeOff v-if="showPassword" :size="18" />
              <Eye v-else :size="18" />
            </button>
          </span>
          <small v-if="errors.password" class="field-error">
            {{ errors.password }}
          </small>
        </div>

        <p v-if="serverError" class="form-error" role="alert">
          {{ serverError }}
        </p>
        <button
          v-if="reapplyAvailable"
          type="button"
          class="text-button"
          @click="openRegistrationStatus"
        >
          查看申请状态并重新提交
        </button>

        <button
          type="submit"
          class="primary-button auth-submit"
          :disabled="auth.loading"
        >
          <span>{{ auth.loading ? "请稍候…" : submitLabel }}</span>
          <ArrowRight v-if="!auth.loading" :size="18" aria-hidden="true" />
        </button>
      </form>

      <p
        v-if="!registrationComplete && !isAdminLogin"
        class="auth-switch"
      >
        {{ isRegister ? "已经有账号？" : "还没有账号？" }}
        <button
          type="button"
          @click="setMode(isRegister ? 'login' : 'register')"
        >
          {{ isRegister ? "直接登录" : "立即注册" }}
        </button>
      </p>
      <p v-else class="auth-switch">
        已提交申请？
        <button type="button" @click="openRegistrationStatus">
          查看审批状态
        </button>
      </p>
    </section>
    <p class="auth-footnote">
      你的上传文件保持私密，只会用于当前账号的对话。
    </p>
  </main>
</template>
