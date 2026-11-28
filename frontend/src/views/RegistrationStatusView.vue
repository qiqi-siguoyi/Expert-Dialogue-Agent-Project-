<script setup lang="ts">
import { ArrowLeft, ClipboardCheck, LockKeyhole, Mail, UserRound } from "lucide-vue-next";
import { reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { ApiError, apiRequest } from "../services/api";
import type { User } from "../types/api";
import SceneryBackdrop from "../components/SceneryBackdrop.vue";

const route = useRoute();
const router = useRouter();
const submitting = ref(false);
const success = ref("");
const error = ref("");
const form = reactive({
  email: typeof route.query.email === "string" ? route.query.email : "",
  currentPassword: "",
  displayName: "",
  newPassword: "",
});

async function submit(): Promise<void> {
  error.value = "";
  success.value = "";
  if (!form.email.trim() || !form.currentPassword || !form.displayName.trim()) {
    error.value = "请填写邮箱、当前密码和昵称。";
    return;
  }
  if (form.newPassword && form.newPassword.length < 8) {
    error.value = "新密码至少需要 8 个字符。";
    return;
  }
  submitting.value = true;
  try {
    const user = await apiRequest<User>("/api/auth/reapply", {
      method: "POST",
      body: JSON.stringify({
        email: form.email.trim(),
        current_password: form.currentPassword,
        display_name: form.displayName.trim(),
        new_password: form.newPassword || null,
      }),
    });
    success.value = `${user.display_name}，资料已重新提交，请等待管理员审批。`;
  } catch (caught) {
    error.value =
      caught instanceof ApiError
        ? caught.message
        : "提交失败，请稍后重试。";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <main class="auth-shell">
    <SceneryBackdrop variant="auth" />
    <section class="auth-card" aria-labelledby="registration-status-title">
      <button
        type="button"
        class="text-button registration-back"
        @click="router.push('/login')"
      >
        <ArrowLeft :size="16" aria-hidden="true" />
        返回登录
      </button>
      <div class="auth-brand">
        <span class="brand-mark" aria-hidden="true">
          <ClipboardCheck :size="23" :stroke-width="1.8" />
        </span>
        <span>XIAOWEI</span>
      </div>
      <div class="auth-intro">
        <p class="eyebrow">申请状态</p>
        <h1 id="registration-status-title">重新提交注册资料</h1>
        <p>账号被退回后，可修改昵称和密码再次提交，原账号与登录凭据仍然有效。</p>
      </div>

      <form class="auth-form" novalidate @submit.prevent="submit">
        <div class="field">
          <label for="reapply-email">注册邮箱</label>
          <span class="field-control">
            <Mail :size="18" aria-hidden="true" />
            <input
              id="reapply-email"
              v-model="form.email"
              type="email"
              autocomplete="email"
              required
            />
          </span>
        </div>
        <div class="field">
          <label for="reapply-password">当前密码</label>
          <span class="field-control">
            <LockKeyhole :size="18" aria-hidden="true" />
            <input
              id="reapply-password"
              v-model="form.currentPassword"
              type="password"
              autocomplete="current-password"
              required
            />
          </span>
        </div>
        <div class="field">
          <label for="reapply-name">昵称</label>
          <span class="field-control">
            <UserRound :size="18" aria-hidden="true" />
            <input
              id="reapply-name"
              v-model="form.displayName"
              type="text"
              autocomplete="nickname"
              maxlength="80"
              required
            />
          </span>
        </div>
        <div class="field">
          <label for="reapply-new-password">新密码（可选）</label>
          <span class="field-control">
            <LockKeyhole :size="18" aria-hidden="true" />
            <input
              id="reapply-new-password"
              v-model="form.newPassword"
              type="password"
              autocomplete="new-password"
              minlength="8"
            />
          </span>
        </div>
        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        <p v-if="success" class="form-success" role="status">{{ success }}</p>
        <button
          type="submit"
          class="primary-button auth-submit"
          :disabled="submitting"
        >
          {{ submitting ? "正在提交…" : "重新提交申请" }}
        </button>
      </form>
    </section>
  </main>
</template>
