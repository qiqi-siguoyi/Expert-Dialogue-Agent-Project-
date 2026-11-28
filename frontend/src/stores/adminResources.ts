import { defineStore } from "pinia";
import { ref } from "vue";

import { ApiError, apiRequest } from "../services/api";
import type {
  AdminBuiltinTool,
  AdminMcpServer,
  AdminMcpTool,
  AdminSkill,
  McpTestResult,
} from "../types/api";

export const useAdminResourcesStore = defineStore("admin-resources", () => {
  const skills = ref<AdminSkill[]>([]);
  const tools = ref<AdminBuiltinTool[]>([]);
  const mcpServers = ref<AdminMcpServer[]>([]);
  const loading = ref(false);
  const error = ref("");

  async function loadAll(): Promise<void> {
    loading.value = true;
    error.value = "";
    try {
      [skills.value, tools.value, mcpServers.value] = await Promise.all([
        apiRequest<AdminSkill[]>("/api/admin/skills"),
        apiRequest<AdminBuiltinTool[]>("/api/admin/tools"),
        apiRequest<AdminMcpServer[]>("/api/admin/mcp-servers"),
      ]);
    } catch (caught) {
      error.value =
        caught instanceof ApiError ? caught.message : "资源配置加载失败。";
    } finally {
      loading.value = false;
    }
  }

  async function saveSkill(
    id: string | null,
    payload: Record<string, unknown>,
  ): Promise<AdminSkill> {
    const skill = await apiRequest<AdminSkill>(
      id ? `/api/admin/skills/${id}` : "/api/admin/skills",
      {
        method: id ? "PATCH" : "POST",
        body: JSON.stringify(payload),
      },
    );
    skills.value = id
      ? skills.value.map((item) => (item.id === id ? skill : item))
      : [...skills.value, skill];
    return skill;
  }

  async function updateTool(
    id: string,
    isEnabled: boolean,
  ): Promise<AdminBuiltinTool> {
    const tool = await apiRequest<AdminBuiltinTool>(
      `/api/admin/tools/${id}`,
      {
        method: "PATCH",
        body: JSON.stringify({ is_enabled: isEnabled }),
      },
    );
    tools.value = tools.value.map((item) =>
      item.id === id ? tool : item,
    );
    return tool;
  }

  async function createMcpServer(
    payload: Record<string, unknown>,
  ): Promise<AdminMcpServer> {
    const server = await apiRequest<AdminMcpServer>(
      "/api/admin/mcp-servers",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
    mcpServers.value = [...mcpServers.value, server];
    return server;
  }

  async function testMcp(id: string): Promise<McpTestResult> {
    return apiRequest<McpTestResult>(
      `/api/admin/mcp-servers/${id}/test`,
      { method: "POST" },
    );
  }

  async function discoverMcp(id: string): Promise<AdminMcpServer> {
    const server = await apiRequest<AdminMcpServer>(
      `/api/admin/mcp-servers/${id}/discover`,
      { method: "POST" },
    );
    mcpServers.value = mcpServers.value.map((item) =>
      item.id === id ? server : item,
    );
    return server;
  }

  async function updateMcpTool(
    tool: AdminMcpTool,
    changes: Partial<Pick<AdminMcpTool, "risk_level" | "is_enabled">>,
  ): Promise<AdminMcpTool> {
    const updated = await apiRequest<AdminMcpTool>(
      `/api/admin/mcp-tools/${tool.id}`,
      {
        method: "PATCH",
        body: JSON.stringify(changes),
      },
    );
    for (const server of mcpServers.value) {
      server.tools = server.tools.map((item) =>
        item.id === tool.id ? updated : item,
      );
    }
    return updated;
  }

  return {
    skills,
    tools,
    mcpServers,
    loading,
    error,
    loadAll,
    saveSkill,
    updateTool,
    createMcpServer,
    testMcp,
    discoverMcp,
    updateMcpTool,
  };
});
