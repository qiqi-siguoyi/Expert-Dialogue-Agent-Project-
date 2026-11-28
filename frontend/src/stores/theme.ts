import { defineStore } from "pinia";
import { ref } from "vue";

export type ThemeMode = "light" | "dark" | "system";
export type ResolvedTheme = "light" | "dark";

const storageKey = "xiaowei-theme";

function readMode(): ThemeMode {
  try {
    const stored = localStorage.getItem(storageKey);
    if (stored === "light" || stored === "dark" || stored === "system") {
      return stored;
    }
  } catch {
    // Fall back to the operating-system preference.
  }
  return "system";
}

function mediaQuery(): MediaQueryList | null {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return null;
  }
  return window.matchMedia("(prefers-color-scheme: dark)");
}

export function resolveTheme(mode: ThemeMode): ResolvedTheme {
  if (mode !== "system") return mode;
  return mediaQuery()?.matches ? "dark" : "light";
}

export function applyTheme(mode: ThemeMode): ResolvedTheme {
  const resolved = resolveTheme(mode);
  document.documentElement.dataset.theme = resolved;
  return resolved;
}

export function initializeTheme(): void {
  applyTheme(readMode());
}

export const useThemeStore = defineStore("theme", () => {
  const mode = ref<ThemeMode>(readMode());
  const resolved = ref<ResolvedTheme>(applyTheme(mode.value));
  const query = mediaQuery();

  function syncSystemTheme(): void {
    if (mode.value === "system") {
      resolved.value = applyTheme("system");
    }
  }

  function setTheme(nextMode: ThemeMode): void {
    mode.value = nextMode;
    try {
      localStorage.setItem(storageKey, nextMode);
    } catch {
      // The applied theme still works when storage is unavailable.
    }
    resolved.value = applyTheme(nextMode);
  }

  function toggleTheme(): void {
    setTheme(resolved.value === "dark" ? "light" : "dark");
  }

  query?.addEventListener("change", syncSystemTheme);

  return {
    mode,
    resolved,
    setTheme,
    toggleTheme,
  };
});
