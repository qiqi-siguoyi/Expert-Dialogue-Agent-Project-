import { createPinia } from "pinia";
import { createApp } from "vue";

import App from "./App.vue";
import router from "./router";
import { initializeTheme } from "./stores/theme";
import "./styles/main.css";

initializeTheme();
createApp(App).use(createPinia()).use(router).mount("#app");
