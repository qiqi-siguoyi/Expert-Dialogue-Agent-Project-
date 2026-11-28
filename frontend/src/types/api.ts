export interface User {
  id: string;
  email: string;
  display_name: string;
  role: "user" | "admin";
  status: "pending" | "active" | "rejected" | "disabled";
  status_reason: string | null;
  created_at: string;
}

export interface AdminUser extends User {
  reviewed_by_id: string | null;
  reviewed_at: string | null;
  last_login_at: string | null;
}

export interface AdminUserList {
  items: AdminUser[];
  next_cursor: string | null;
  total: number;
}

export interface AdminAgent {
  id: string;
  kind: "default" | "expert";
  name: string;
  description: string;
  system_prompt: string;
  is_enabled: boolean;
  user_ids: string[];
  skill_ids: string[];
  tool_ids: string[];
  mcp_tool_ids: string[];
}

export interface AdminSkill {
  id: string;
  name: string;
  description: string;
  instructions: string;
  is_enabled: boolean;
}

export interface AdminBuiltinTool {
  id: string;
  identifier: string;
  display_name: string;
  description: string;
  input_schema: Record<string, unknown>;
  is_enabled: boolean;
}

export interface AdminMcpTool {
  id: string;
  server_id: string;
  name: string;
  description: string;
  input_schema: Record<string, unknown>;
  risk_level: "read_only" | "side_effecting";
  is_enabled: boolean;
}

export interface AdminMcpServer {
  id: string;
  name: string;
  url: string;
  auth_token_hint: string | null;
  is_enabled: boolean;
  last_test_status: string;
  tools: AdminMcpTool[];
}

export interface McpTestResult {
  status: string;
  message: string;
  tools_found: number;
}

export type UserStatus = User["status"];

export interface AdminAuditLog {
  id: string;
  actor_id: string | null;
  actor_display_name: string | null;
  action: string;
  target_type: string;
  target_id: string;
  change_summary: Record<string, unknown>;
  source_ip: string | null;
  created_at: string;
}

export interface AdminAuditList {
  items: AdminAuditLog[];
  next_cursor: string | null;
}

export interface ModelConfig {
  base_url: string;
  model_name: "4.1flash";
  context_token_limit: number;
  api_key_hint: string | null;
  last_test_status: string;
}

export interface ModelConfigUpdate {
  base_url: string;
  api_key?: string;
  context_token_limit: number;
}

export interface ModelTestResult {
  status: string;
  message: string;
}

export interface AdminSystemSettings {
  default_conversation_token_limit: number;
  recent_token_budget: number;
  summary_token_budget: number;
  output_token_reserve: number;
  warning_threshold: number;
  tool_timeout_seconds: number;
  max_tool_rounds: number;
}

export interface ConversationUsage {
  conversation_id: string;
  token_limit: number;
  used_input_tokens: number;
  used_output_tokens: number;
  used_total_tokens: number;
  reserved_tokens: number;
  remaining_tokens: number;
  revision: number;
}

export interface UsageBucket {
  label: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  event_count: number;
}

export interface UsageSummary {
  days: number;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  event_count: number;
  by_day: UsageBucket[];
  by_user: UsageBucket[];
  by_agent: UsageBucket[];
  by_purpose: UsageBucket[];
}

export interface UsageEvent {
  id: string;
  user_id: string;
  user_name: string;
  conversation_id: string;
  agent_id: string | null;
  purpose: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated: boolean;
  status: string;
  created_at: string;
}

export interface UsageEventList {
  items: UsageEvent[];
  next_cursor: string | null;
}

export interface Conversation {
  id: string;
  title: string;
  agent_id: string;
  token_limit: number;
  last_message_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AvailableAgent {
  id: string;
  name: string;
  description: string;
  kind: "default" | "expert";
}

export interface AvailableAgentList {
  items: AvailableAgent[];
}

export interface ConversationList {
  items: Conversation[];
  next_cursor: string | null;
}

export interface Citation {
  index: number;
  attachment_id: string;
  attachment_name: string;
  ordinal: number;
  excerpt: string;
  score: number;
  kind?: "document" | "image";
}

export type MessageRole = "user" | "assistant";
export type MessageStatus = "pending" | "completed" | "stopped" | "failed";

export interface Message {
  id: string;
  conversation_id: string;
  role: MessageRole;
  content: string;
  status: MessageStatus;
  model: string | null;
  error_code: string | null;
  created_at: string;
  citations: Citation[];
}

export interface MessageList {
  items: Message[];
}

export type AttachmentKind = "document" | "image";
export type AttachmentStatus =
  | "uploaded"
  | "processing"
  | "ready"
  | "failed";

export interface Attachment {
  id: string;
  conversation_id: string;
  original_name: string;
  content_type: string;
  size_bytes: number;
  kind: AttachmentKind;
  status: AttachmentStatus;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface StreamMeta {
  stream_id: string;
  user_message_id: string;
  assistant_message_id: string;
  model: string;
  citations: Citation[];
}

export interface StreamDone {
  message_id: string;
  status: MessageStatus;
  usage: Record<string, number> | null;
}

export interface StreamError {
  code: string;
  message: string;
  retryable: boolean;
}

export interface ToolActivity {
  tool_name: string;
  status: string;
  result_excerpt?: string;
  call_id?: string;
}

export interface ToolConfirmation {
  confirmation_id: string;
  tool_name: string;
  arguments_summary: Record<string, unknown>;
  expires_at: string;
}
