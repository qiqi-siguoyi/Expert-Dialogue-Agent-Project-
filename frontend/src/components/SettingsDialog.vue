<script setup lang="ts">
import {
  FileText,
  Monitor,
  Moon,
  ShieldCheck,
  Sun,
  X,
} from "lucide-vue-next";
import {
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  useId,
  watch,
} from "vue";

import { useAuthStore } from "../stores/auth";
import { useThemeStore, type ThemeMode } from "../stores/theme";

const props = defineProps<{
  open: boolean;
}>();

const emit = defineEmits<{
  close: [];
}>();

const auth = useAuthStore();
const theme = useThemeStore();
const titleId = useId();
const dialog = ref<HTMLElement | null>(null);
const closeButton = ref<HTMLButtonElement | null>(null);
const themes: { value: ThemeMode; label: string; icon: unknown }[] = [
  { value: "light", label: "浅色", icon: Sun },
  { value: "dark", label: "深色", icon: Moon },
  { value: "system", label: "跟随系统", icon: Monitor },
];

function onKeydown(event: KeyboardEvent): void {
  if (!props.open) return;
  if (event.key === "Escape") {
    emit("close");
    return;
  }
  if (event.key !== "Tab" || !dialog.value) return;
  const focusable = Array.from(
    dialog.value.querySelectorAll<HTMLElement>(
      "button:not(:disabled), [href], input:not(:disabled)",
    ),
  );
  if (!focusable.length) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

watch(
  () => props.open,
  async (open) => {
    document.body.style.overflow = open ? "hidden" : "";
    if (open) {
      await nextTick();
      closeButton.value?.focus();
    }
  },
);

onMounted(() => window.addEventListener("keydown", onKeydown));
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown);
  document.body.style.overflow = "";
});
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="dialog-backdrop" @click.self="emit('close')">
      <section
        ref="dialog"
        class="settings-dialog"
        role="dialog"
        aria-modal="true"
        :aria-labelledby="titleId"
      >
        <header>
          <div>
            <p class="eyebrow">工作台设置</p>
            <h2 :id="titleId">偏好与账号</h2>
          </div>
          <button
            ref="closeButton"
            type="button"
            class="icon-button"
            aria-label="关闭设置"
            @click="emit('close')"
          >
            <X :size="18" />
          </button>
        </header>

        <section class="settings-section">
          <h3>账号</h3>
          <div class="settings-account">
            <span class="user-avatar">
              {{
                Array.from(auth.user?.display_name ?? "A")
                  .slice(0, 2)
                  .join("")
              }}
            </span>
            <span>
              <strong>{{ auth.user?.display_name }}</strong>
              <small>{{ auth.user?.email }}</small>
            </span>
          </div>
        </section>

        <section class="settings-section">
          <h3>外观</h3>
          <div class="theme-options" role="radiogroup" aria-label="主题">
            <button
              v-for="option in themes"
              :key="option.value"
              type="button"
              role="radio"
              :aria-checked="theme.mode === option.value"
              :class="{ active: theme.mode === option.value }"
              @click="theme.setTheme(option.value)"
            >
              <component :is="option.icon" :size="17" />
              {{ option.label }}
            </button>
          </div>
        </section>

        <section class="settings-section settings-facts">
          <h3>运行信息</h3>
          <p>
            <ShieldCheck :size="15" />
            模型：DeepSeek Chat（由后端安全配置）
          </p>
          <p>
            <FileText :size="15" />
            文档：PDF、DOCX、TXT、Markdown，单文件 20 MB
          </p>
          <p>
            <FileText :size="15" />
            图片：PNG、JPG、WEBP、GIF，仅存储与预览
          </p>
        </section>
      </section>
    </div>
  </Teleport>
</template>
