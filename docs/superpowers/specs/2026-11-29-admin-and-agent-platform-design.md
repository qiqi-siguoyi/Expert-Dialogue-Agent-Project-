# XIAOWEI 单租户管理后台与专家 Agent 平台设计规格

日期：2026-11-29
状态：已完成交互设计确认，等待书面规格审阅

## 1. 项目目标

项目名称为 **XIAOWEI**。在现有应用基础上增加单租户管理后台，形成可运营的多用户对话 Agent 平台。管理员能够审批注册、管理用户状态、监控 Token 用量、配置模型凭据，并创建由不同提示词、工具、技能和 MCP 工具组成的专家 Agent，分配给指定用户使用。

系统仍然部署为一个 Vue SPA、一个 FastAPI 模块化单体、一个 ARQ Worker，以及现有 MySQL、Redis、MinIO。首版不拆分独立管理前端或独立管理服务。

## 2. 已确认的产品决策

- 单租户部署，仅区分普通用户和管理员。
- 系统默认 Agent 名称为“琦琦”，对所有启用用户开放，且不可删除或改名。
- 管理员可以创建、编辑、启停专家 Agent，并分配给一个或多个用户。
- 用户在新建会话时，从“琦琦”和本人已获授权的专家 Agent 中选择。
- 会话创建后绑定一个 Agent，不能在会话中途切换。
- 专家 Agent 不做版本管理。配置修改立即影响该 Agent 所有会话的后续消息；正在进行的请求使用请求开始时的配置快照。
- 技能仅为 Markdown 指令包，不包含脚本、可执行文件或附件资源。
- 工具来源仅包括系统内置工具和 MCP 工具，不支持管理员自定义 HTTP/API 工具。
- MCP 仅支持远程 Streamable HTTP，不支持本机 `stdio` MCP。
- MCP 只读工具可以自动执行；有外部副作用的工具必须由用户确认。
- 系统模型固定为 `4.1flash`。专家 Agent 不覆盖模型，管理台不提供模型切换。
- 每个会话具有生命周期累计 Token 额度。默认值初始为 `500000`，可被管理员修改；管理员也可覆盖单个会话的额度。
- 每个会话的上下文记忆采用“长期轮次滚动摘要 + 近期完整轮次”策略。
- 注册需要管理员审批。用户被拒绝后，可以验证原密码、修改资料并重新提交。
- 审批结果通过页面状态查询，不发送邮件。

## 3. 总体架构

### 3.1 前端

继续使用现有 Vue 3、TypeScript、Vite、Pinia 和 Vue Router：

- 产品标题、登录页、工作台、浏览器标题和 FastAPI OpenAPI 标题统一使用 `XIAOWEI` 品牌名。
- 普通工作台增加审批状态页面、Agent 选择器、Token 额度进度和工具确认对话框。
- `/admin` 使用独立管理布局和管理端路由守卫。
- 管理页面包括概览、注册审批、用户管理、Token 监控、Agent 管理、工具、技能、MCP 服务、模型配置、系统配置和审计日志。
- 前端路由守卫只负责体验，所有管理权限由后端接口强制校验。

### 3.2 后端

FastAPI 继续采用模块化单体，内部新增以下边界：

- `identity`：角色、用户状态、注册、重新提交、审批、封禁和管理员初始化。
- `agents`：Agent 注册表、资源绑定、用户授权和会话绑定。
- `agent_runtime`：提示词组装、技能加载、模型调用循环、工具执行和流式事件。
- `memory`：长期摘要、近期轮次选择和记忆压缩。
- `usage`：Token 事件账本、会话额度预占和结算。
- `model_gateway`：固定 `4.1flash` 的模型调用、Provider 凭据和连接测试。
- `mcp_gateway`：Streamable HTTP 连接、工具发现、风险策略和执行。
- `audit`：管理员操作审计。

现有聊天路由保留，但消息生成改由 Agent 运行时统一编排。现有认证依赖增加用户状态检查，新增管理员依赖。

### 3.3 数据与缓存

- MySQL 是用户、Agent、配置、会话、记忆、用量事件和审计的唯一业务数据源。
- Redis 保存登录会话、额度预占、会话锁、流取消标记、MCP 临时确认状态和现有检索缓存。
- MinIO 继续保存原始附件。
- ARQ Worker 处理文档索引和长期记忆压缩。

## 4. 角色、用户状态与权限

### 4.1 角色

- `user`：使用默认 Agent“琦琦”和已授权专家 Agent。
- `admin`：拥有普通用户能力和全部管理能力。

角色不能由注册请求设置。首个管理员必须通过显式的首次启动配置或命令行创建。

### 4.2 用户状态

- `pending`：已注册，等待审批。不能获得业务登录会话。
- `active`：已启用，可以登录和使用业务功能。
- `rejected`：审批拒绝。可验证原密码后修改资料并重新提交。
- `disabled`：被管理员封禁。不能登录，已有会话也不能继续发送消息。

允许的状态转换：

- `pending -> active`
- `pending -> rejected`
- `rejected -> pending`，由用户重新提交触发
- `active -> disabled`
- `disabled -> active`

管理员不能封禁自己，也不能使系统中最后一个可用管理员失效。

### 4.3 管理员初始化

首次部署通过 `BOOTSTRAP_ADMIN_EMAIL` 和 `BOOTSTRAP_ADMIN_PASSWORD` 创建管理员。初始化逻辑必须幂等：

- 仅当系统中没有管理员时执行。
- 邮箱已存在时不得静默提升或覆盖密码。
- 完成后日志只记录管理员 ID 和邮箱掩码，不记录密码。
- 同时提供 `python -m app.cli create-admin` 作为恢复方式，二者复用同一个服务。

## 5. 核心数据模型

所有主表沿用 UUID、`created_at` 和 `updated_at`。通过 Alembic 增量迁移现有数据库。

### 5.1 用户

`users` 增加：

- `role`：`user` 或 `admin`
- `status`：`pending`、`active`、`rejected` 或 `disabled`
- `status_reason`：拒绝或封禁原因
- `reviewed_by_id`、`reviewed_at`
- `last_login_at`

现有用户迁移为 `role=user`、`status=active`。

### 5.2 Agent 与资源

- `agents`：类型 `default|expert`、名称、描述、系统提示词、启用状态、创建人。
- `agent_assignments`：专家 Agent 与用户的多对多授权，唯一约束为 `(agent_id, user_id)`。
- `skills`：名称、描述、Markdown 指令、启用状态。
- `tools`：系统内置工具的稳定标识、名称、描述、风险等级和启用状态。
- `mcp_servers`：名称、Streamable HTTP URL、加密认证信息、全局启用状态、连接状态和最后测试时间。
- `mcp_tools`：所属 MCP 服务、工具名、描述、输入 JSON Schema、风险等级和启用状态。
- `agent_tools`、`agent_skills`、`agent_mcp_tools`：Agent 的具体资源绑定。

默认 Agent 必须存在，名称固定为“琦琦”，不可删除或改名。被会话引用的 Agent 和资源采用停用，不做物理删除。

### 5.3 会话与额度

`conversations` 增加：

- `agent_id`：创建时绑定，用户不可修改
- `token_limit`：创建时继承管理员默认额度，可被管理员单会话覆盖

`conversation_usage` 保存快速汇总：

- `used_input_tokens`
- `used_output_tokens`
- `used_total_tokens`
- `reserved_tokens`
- `revision`

`token_usage_events` 是不可变明细：

- 用户、会话、消息、Agent
- 用途：`chat`、`regenerate`、`memory_summary`、`tool_loop`
- 模型、输入 Token、输出 Token、合计 Token
- 是否为估算值、请求状态、开始和结束时间
- 上游返回的脱敏 usage 数据

会话额度是否耗尽不单独存状态，而是根据 `used_total_tokens + reserved_tokens` 与 `token_limit` 实时计算。

### 5.4 记忆与工具调用

`conversation_memories` 保存：

- 当前滚动摘要
- `summarized_through_message_id`
- 摘要 Token 估算数
- 压缩版本号
- 最后尝试时间、最后错误

`tool_invocations` 保存：

- 所属会话、助手消息、Agent
- 内置工具或 MCP 工具标识
- 风险等级
- 参数脱敏摘要
- 结果脱敏摘要
- 状态、耗时和错误码

### 5.5 管理与运行配置

- `admin_audit_logs`：管理员、动作、目标、变更字段摘要、时间、来源 IP。
- `runtime_model_config`：Provider Base URL、模型上下文 Token 上限、加密 API Key、Key 掩码、最后测试状态。
- `system_settings`：默认会话额度、近期轮次预算、摘要预算、输出预留、工具超时、最大工具轮次和预警阈值。

模型配置中的模型名固定为 `4.1flash`，不允许通过管理接口修改。

## 6. 注册、审批与用户管理流程

### 6.1 注册

注册成功后创建 `pending` 用户，不签发会话 Cookie。前端显示“等待管理员审批”。

### 6.2 登录状态反馈

登录接口先验证邮箱和密码，再检查状态：

- `pending`：返回 `registration_pending`，不签发 Cookie。
- `rejected`：返回 `registration_rejected` 和拒绝原因，不签发 Cookie。
- `disabled`：返回 `account_disabled`，不签发 Cookie。
- `active`：签发正常会话。

状态信息只在密码验证成功后返回，避免账号枚举。

### 6.3 重新提交

被拒绝用户提交邮箱、原密码、昵称和可选新密码。后端再次验证原密码，更新资料并将状态改为 `pending`。重新提交必须限流，旧拒绝记录保留在审计日志中。

### 6.4 审批与封禁

- 管理员批准 `pending` 用户时改为 `active`。
- 管理员拒绝时必须填写理由，改为 `rejected`。
- 管理员封禁 `active` 用户时改为 `disabled`。
- 封禁后，每次业务鉴权都检查数据库状态；已有 JWT 即使未过期也不能继续访问。
- 重新启用后改为 `active`，用户需要重新登录。

## 7. 会话与 Agent 选择

用户可通过 `GET /api/agents/available` 获取默认 Agent“琦琦”和本人已授权的启用专家 Agent。

创建会话时客户端提交 `agent_id`；未提交时选择“琦琦”。后端必须重新校验：

- 用户处于 `active`
- Agent 已启用
- Agent 是默认 Agent“琦琦”，或存在对当前用户的授权

会话的 `agent_id` 创建后不可更改。切换 Agent 必须新建会话。

管理员修改专家 Agent 后，下一次消息读取最新配置。停用 Agent 或撤销授权后，已有会话保留历史但变为只读。

## 8. 会话记忆

### 8.1 记忆组成

每个会话维护一份滚动长期摘要和若干近期完整轮次。近期完整轮次优先保留当前任务的连续语义；较早轮次被合并进摘要。

摘要记录覆盖到的最后消息 ID，压缩只能处理该消息之后的已完成轮次，避免重复摘要。

### 8.2 压缩时机

助手回复完成后，如果未摘要的近期轮次超过“近期轮次预算”，后端向 ARQ 入队压缩任务。

下一次请求开始时，如果待摘要轮次仍然超过预算，系统在会话锁内同步完成一次压缩后再构造上下文。同一会话的压缩任务必须串行且幂等。

压缩输入由旧摘要和最旧的一段未摘要完整轮次组成。输出必须包含事实、用户偏好、已确认决定、未完成任务、重要约束和必要的对话线索。

### 8.3 初始预算

以下为可直接使用的初始值，管理员可在系统配置中调整：

- 近期完整轮次：`12000` Token
- 长期摘要：`4000` Token
- 单次输出预留：`4000` Token
- 上下文 Token 估算安全余量：`10%`

模型上下文总上限由 `runtime_model_config.context_token_limit` 提供。该配置缺失或不足时禁止调用模型，并给出明确的配置错误。

### 8.4 上下文预算分配

单次请求按以下优先级装入：

1. 基础安全指令和 Agent 系统提示词
2. 当前用户消息
3. 输出预留
4. 近期完整轮次
5. 长期摘要
6. 检索文档片段
7. 技能简介、工具定义和工具结果

目录型内容可以省略；当前消息和必要的安全指令不可省略。如果当前消息、系统指令和输出预留本身已经超过模型上下文，返回明确错误。

### 8.5 失败行为

摘要失败时继续使用上一版摘要。系统只装入能够放下的最新完整轮次，并通过结构化状态提示“较早上下文未能载入”。不得把失败摘要当作成功结果覆盖旧摘要。

摘要模型调用同样计费到当前会话额度，并记录 `purpose=memory_summary`。

## 9. 模型与 Token 额度

### 9.1 固定模型

所有 Agent 和记忆摘要统一使用 `4.1flash`。管理台只配置 Provider Base URL、API Key 和模型上下文上限，不提供模型选择。

API Key 使用 `SECRET_ENCRYPTION_KEY` 派生的 AES-GCM 密钥加密。前端只看到掩码和最后更新时间。连接测试由后端完成。

### 9.2 会话累计额度

默认额度为 `500000` Token。新建会话继承当时的管理员默认额度；已有会话保留自身额度。管理员可以覆盖单会话额度。

所有以下模型调用计入会话额度：

- 正常对话
- 重新生成
- 长期记忆摘要
- Agent 工具循环中的每一次模型调用

### 9.3 预占与结算

每次调用模型前：

1. 获取会话额度锁。
2. 保守估算本次输入 Token，并加上本次最大输出 Token。
3. 在 `conversation_usage` 中增加预占值。
4. 如果 `used_total_tokens + reserved_tokens + 本次预占 > token_limit`，拒绝调用并返回 `conversation_quota_exhausted`。

调用结束后：

1. 优先使用上游返回的 usage 作为实际值。
2. 写入不可变 `token_usage_events`。
3. 减少预占并将实际值计入已消费汇总。
4. 在同一个数据库事务中更新 `conversation_usage`。

如果请求已发往上游但没有 usage，按保守估算结算并标记 `estimated=true`。不能用 0 结算中断请求。流式请求异常、取消和并发请求也必须完成结算。

### 9.4 展示

普通用户可以看到当前会话已消费、额度和剩余值，并在达到预警阈值时提示。管理员可以额外看到预占量和所有用途的明细。

重置额度不在旧事件上做减法；管理员操作创建新的额度基准审计记录。

## 10. Agent 运行时

### 10.1 请求快照

每条消息开始时读取 Agent、技能、工具、MCP 工具和运行参数，形成当前请求的内存快照。配置在请求中途变化不会影响该请求。

### 10.2 提示词组装

系统提示词由以下部分组成：

- 平台安全与行为基础指令
- Agent 自定义提示词
- 当前长期摘要
- 当前会话相关文档
- 可用技能的简介
- 可用工具和 MCP 工具定义

完整技能指令不默认装入上下文。Agent 可通过内置 `load_skill` 按名称加载。

### 10.3 技能

技能是纯 Markdown 指令资源。加载后只增加当前请求上下文，不执行代码，不访问文件系统。

加载前必须验证该技能已绑定到当前 Agent 且处于启用状态。单个技能内容和加载次数受系统配置限制，超限时返回结构化错误。

### 10.4 工具循环

- 模型可以返回一个或多个工具调用。
- 工具必须属于当前 Agent 且处于启用状态。
- 工具按顺序执行，不并行执行。
- 默认最大工具轮次为 `6`，硬上限为 `12`。
- 默认单工具超时为 `30` 秒。
- 单个工具结果最多 `16000` 字符，超出后截断并标注。
- 工具错误作为结构化工具结果返回模型。
- 达到最大轮次或额度耗尽时停止循环。

每轮工具调用后，模型再次获得更新后的上下文。系统不得信任模型提供的工具名称、MCP URL 或权限范围，所有权限均以服务端配置为准。

### 10.5 副作用确认

工具风险等级为 `read_only` 或 `side_effecting`。

- `read_only` 自动执行。
- `side_effecting` 在执行前写入 Redis 临时确认记录，有效期 `5` 分钟，并通过 SSE 发送 `tool_confirmation_required`。
- 用户通过会话工具确认接口批准或拒绝。
- 拒绝后把“用户拒绝执行”作为结构化工具结果返回模型。
- 确认超时视为拒绝，并发送 `tool_confirmation_expired`。

内置工具默认风险等级由系统代码定义；MCP 工具的风险等级由管理员配置。上游没有声明风险时默认按 `side_effecting` 处理。

## 11. MCP 集成

### 11.1 服务管理

管理员添加 MCP 服务 URL 和认证信息，执行连接测试并发现工具。系统保存工具名称、描述和输入 Schema。管理员可以启用或停用整个服务以及单个工具。

### 11.2 网络与安全

- 仅支持 Streamable HTTP。
- 生产环境默认只允许 HTTPS。
- 默认拒绝本机、回环、链路本地和私网目标。
- 如确需访问私网，必须通过部署级显式白名单开启。
- 连接和重定向后都重新执行目标地址校验，防止 SSRF。
- MCP 凭据加密保存，不返回浏览器、不写入普通日志、不进入模型上下文。
- 工具参数和结果只保存脱敏摘要；过大的结果只保留截断摘要。

### 11.3 调用

MCP 会话应短生命周期打开并关闭。连接失败、认证失败、工具不存在、超时和非法响应分别映射为稳定错误码。只读调用可以按安全策略有限重试；副作用调用不自动重试。

## 12. 管理 API 与页面

### 12.1 管理页面

- `/admin`：概览
- `/admin/registrations`：注册审批
- `/admin/users`：用户与单会话额度
- `/admin/usage`：Token 监控
- `/admin/agents`：专家 Agent 和用户分配
- `/admin/tools`：内置工具
- `/admin/skills`：技能
- `/admin/mcp`：MCP 服务和工具
- `/admin/model`：Provider 与 API Key
- `/admin/settings`：额度、记忆和工具运行参数
- `/admin/audit`：审计日志

所有列表使用服务端搜索、筛选和游标翻页。破坏性操作和审批操作必须有加载、成功和失败状态。

### 12.2 API

管理 API：

- `/api/admin/registrations`
- `/api/admin/users`
- `/api/admin/agents`
- `/api/admin/tools`
- `/api/admin/skills`
- `/api/admin/mcp-servers`
- `/api/admin/model`
- `/api/admin/usage`
- `/api/admin/settings`
- `/api/admin/audit-logs`

普通用户 API：

- `GET /api/agents/available`
- `GET /api/conversations/{id}/usage`
- `POST /api/conversations/{id}/tool-confirmations/{confirmation_id}`

用户 Agent 选择通过创建会话接口的 `agent_id` 字段提交。

### 12.3 Token 监控

Token 页面提供：

- 所选时间范围内输入、输出和合计 Token
- 按用户、Agent、用途和状态筛选
- 每日趋势
- 已消费、预占、额度和剩余量
- 会话下钻
- 模型调用事件下钻
- 实际值和估算值的明确标识

不展示费用金额，因为系统没有模型价格配置。

## 13. 流式事件与错误

原有 `meta`、`delta`、`done` 和 `error` 事件保留。新增事件：

- `memory_status`：是否发生摘要、是否有旧上下文未载入
- `tool_confirmation_required`
- `tool_started`
- `tool_finished`
- `usage`：请求内部的阶段用量

稳定错误码至少包括：

- `registration_pending`
- `registration_rejected`
- `account_disabled`
- `agent_unavailable`
- `agent_access_denied`
- `conversation_quota_exhausted`
- `model_not_configured`
- `model_auth_failed`
- `model_unavailable`
- `memory_compaction_failed`
- `tool_confirmation_expired`
- `tool_denied`
- `tool_timeout`
- `mcp_unavailable`
- `secret_decryption_failed`

用户可读错误不得包含堆栈、密钥、上游原始响应或完整工具参数。

## 14. 审计与安全

必须审计：

- 管理员初始化
- 批准、拒绝、封禁和启用用户
- 修改单会话额度
- 创建、修改、启停和分配 Agent
- 修改技能、工具和 MCP 服务
- 修改模型 Provider 或 API Key
- 修改系统运行配置

审计记录包含操作者、动作、目标、字段变更摘要、时间和来源 IP。API Key、MCP 认证信息和工具敏感参数必须掩码。

所有管理员写接口继续经过现有 Origin 校验，并由后端管理员依赖强制授权。浏览器界面不缓存明文密钥。

## 15. 兼容与数据迁移

按以下顺序增加 Alembic 迁移：

1. 用户角色、状态、审批字段和审计日志。
2. Agent、资源、授权和会话绑定。
3. 模型配置、Token 额度、用量事件和记忆。
4. 工具调用记录和系统运行参数。

迁移规则：

- 现有用户设为普通启用用户。
- 自动创建名称为“琦琦”的默认 Agent。
- 现有会话绑定默认 Agent“琦琦”。
- 现有会话的 `token_limit` 回填为 `500000`。
- 能从旧消息 `usage` 中解析的 Token 回填为历史事件；缺失值不伪造。
- 数据库中尚无模型 Key 时，可将现有环境变量 Key 在首次启动时加密导入。
- 保留所有现有会话、消息、附件和 MinIO 对象。

回滚不得删除用户、会话、消息、附件或 MinIO 对象。

## 16. 测试策略

### 16.1 后端

单元测试和 API 集成测试覆盖：

- 管理员初始化的幂等性和安全边界
- 注册、审批、拒绝、重新提交、封禁和启用状态机
- 最后一个管理员保护
- 封禁后 JWT 请求被拒绝
- 默认和专家 Agent 的访问控制
- 会话创建时 Agent 不可伪造
- Agent 修改对下一次请求生效
- 会话累计额度的预占、并发、结算和估算回填
- 额度不足时不调用上游模型
- 长期摘要增量更新、幂等和失败回退
- 上下文预算优先级
- 技能加载权限
- 工具轮次、超时、截断和错误隔离
- 副作用工具确认和超时
- MCP 工具发现、认证、超时和 SSRF 防护
- API Key 加密、掩码和不可回读
- Token 聚合和审计日志

### 16.2 前端

- 审批状态和重新提交表单
- Agent 可用列表和新建会话选择
- 会话额度进度
- 工具确认对话框
- 管理台列表、筛选、分页和危险操作确认
- 管理路由守卫和后端 403 回退

### 16.3 Playwright 端到端

1. 首次管理员初始化，审批用户，拒绝后用户修改资料重新提交，最终批准登录。
2. 封禁用户并确认已有会话不能继续发送；重新启用后可重新登录。
3. 用户使用默认 Agent“琦琦”，并只能看到分配给自己的专家 Agent。
4. 新会话继承 `500000` Token 额度，额度耗尽后不能继续调用模型。
5. 长对话触发摘要，近期轮次保持完整，历史信息保留在摘要中。
6. 管理员配置技能、内置工具和 MCP，只读工具自动执行，副作用工具要求确认。
7. Token 监控按用户、Agent 和用途正确汇总并支持下钻。
8. 管理员修改专家 Agent 后，所有既有会话的下一轮立即使用新配置。

### 16.4 质量门

实施完成的验证命令必须包括：

- `pytest backend/tests -v`
- `npm test --prefix frontend`
- `npm run typecheck --prefix frontend`
- `npm run build --prefix frontend`
- `docker compose config --quiet`
- 启动 Compose 后的核心 Playwright 测试

现有聊天、附件、引用、视觉和移动端测试必须继续通过。

## 17. 首版不包含

- 多租户、组织、团队和租户级管理员
- 专家 Agent 版本历史、发布版本和回滚
- 本机 `stdio` MCP
- 自定义 HTTP/API 工具
- 含脚本或资源的可执行技能
- 邮件和外部消息通知
- 费用金额、模型价格、账单和支付
- 跨会话用户级长期记忆
- 用户自行删除账号或修改角色
- 模型切换

## 18. 验收标准

1. 产品名称为 `XIAOWEI`，默认 Agent 名称为“琦琦”，两者在用户界面、OpenAPI 标题和初始化数据中一致。
2. 首次部署可安全创建管理员，重复启动不会覆盖管理员密码。
3. 新注册用户处于待审批状态，审批前无法访问业务 API。
4. 被拒绝用户可以修改资料并重新提交，管理员可查看历史审批记录。
5. 管理员可以封禁和启用用户，用户状态在登录和每次业务请求中强制校验。
6. 默认 Agent“琦琦”对所有启用用户可用，专家 Agent 仅对获授权用户可见。
7. 用户在新建会话时选择 Agent，会话创建后不能切换。
8. 专家 Agent 修改后立即影响已有会话的后续消息。
9. 每个会话默认额度为 `500000` Token，所有模型调用统一累计且不能超支。
10. 长对话使用滚动摘要和近期完整轮次，摘要调用计入会话额度。
11. 管理台可以配置加密 API Key，并确认模型固定为 `4.1flash`。
12. 管理员可以管理内置工具、纯 Markdown 技能和远程 Streamable HTTP MCP。
13. 只读 MCP 工具可以自动执行，副作用工具必须用户确认。
14. Token 监控可以按用户、Agent、日期和用途汇总并下钻到事件。
15. 所有管理操作进入审计日志，密钥和敏感参数不会回传浏览器。
16. 现有用户、会话、消息、附件和文档引用在迁移后继续可用。
17. 现有测试、前端构建、Compose 校验和端到端测试全部通过。
