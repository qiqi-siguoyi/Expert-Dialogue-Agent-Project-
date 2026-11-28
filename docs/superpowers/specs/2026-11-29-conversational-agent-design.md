# 对话 Agent Web 应用设计规格

日期：2026-11-29  
状态：已通过交互设计确认，等待书面规格审阅

## 1. 项目目标

在当前空目录中构建一个可本地运行、可继续扩展的多用户对话 Agent Web 应用。产品参考 DeepSeek 网页对话版的低干扰布局和交互方式，首版同时支持流式聊天、历史会话和基于上传文档的问答。

技术栈固定为：

- 前端：Vue 3、TypeScript、Vite、Pinia、Vue Router
- 后端：FastAPI、Python 3.12、SQLAlchemy 2、Alembic
- 中间件：MySQL 8、Redis 7、MinIO
- 模型：DeepSeek OpenAI 兼容 API
- 部署：Docker Compose；中间件、后端、Worker 和前端均容器化

## 2. 用户与核心流程

### 2.1 用户流程

1. 用户注册或登录。
2. 进入对话工作台，可从欢迎页选择示例提示或新建会话。
3. 用户发送消息，助手通过 SSE 逐步显示回答。
4. 用户可以停止生成、复制回答、重新生成，或在编辑用户消息后重发。
5. 用户可上传受支持的文件；文件解析完成后，可在同一会话中基于文件内容提问。
6. 历史会话、消息和附件状态在刷新页面或服务重启后仍然存在。

### 2.2 用户隔离

- 用户只能访问自己的会话、消息和附件。
- 所有按 ID 访问的资源都必须同时校验当前用户归属。
- 管理员、团队、分享和组织权限不在首版范围内。

## 3. 界面设计

### 3.1 布局

- 登录/注册页：品牌标识、表单、清晰的错误反馈和主题适配。
- 桌面端：可折叠左侧栏 + 主对话区。
- 移动端：抽屉式侧栏、固定底部输入区、适配安全区域。
- 左侧栏：新建对话、会话搜索、按时间分组的历史会话、重命名、删除、设置和退出。
- 欢迎页：产品标识、简短问候、4 个可点击示例提示。
- 对话区：适中行宽、Markdown 排版、代码高亮、复制按钮、来源引用卡片。
- 输入区：多行输入、附件按钮、拖拽上传、发送/停止按钮、快捷键提示。

### 3.2 视觉方向

- 克制、清爽的蓝灰配色，避免厚重边框和过多装饰。
- 圆角输入卡、柔和阴影和轻量过渡动画。
- 浅色和深色主题均需可用，主题偏好保存在本地。
- 字体、间距和空状态需在桌面及移动端保持一致的信息层级。

### 3.3 键盘与可访问性

- Enter 发送，Shift+Enter 换行。
- 所有图标按钮提供可访问名称。
- 焦点状态清晰，错误和上传状态不只依赖颜色。
- 流式输出过程中保证屏幕阅读器能获知生成状态和完成状态。

## 4. 技术架构

### 4.1 组件边界

- `frontend`：Vue SPA，负责路由、展示、会话状态、SSE 消费和上传交互。
- `backend`：FastAPI API，负责认证、资源权限、会话与消息、附件元数据、检索编排和模型流式代理。
- `worker`：独立 ARQ 进程，连接 Redis、MySQL 和 MinIO，负责文档抽取、分块和索引状态更新。
- `mysql`：业务数据唯一持久化数据源。
- `redis`：登录会话许可名单、限流、流取消信号、短期检索缓存及 ARQ 队列。
- `minio`：保存原始上传文件。

采用模块化单体而不是微服务。API 内部按认证、会话、消息、附件、RAG、模型客户端拆分为独立模块，以便后续拆分或测试。

### 4.2 目录方向

```text
.
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── worker/
│   ├── migrations/
│   └── tests/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── stores/
│   │   ├── views/
│   │   ├── services/
│   │   └── styles/
│   └── tests/
├── deploy/
├── docs/
├── compose.yml
└── .env.example
```

## 5. 数据模型

所有主键使用 UUID。所有业务表包含 `created_at` 和 `updated_at`。

### 5.1 users

- `id`
- `email`：唯一、规范化为小写
- `display_name`
- `password_hash`
- `created_at`
- `updated_at`

### 5.2 conversations

- `id`
- `user_id`：外键
- `title`
- `last_message_at`
- `created_at`
- `updated_at`

### 5.3 messages

- `id`
- `conversation_id`：外键
- `role`：`user` 或 `assistant`
- `content`
- `status`：`pending`、`completed`、`stopped`、`failed`
- `model`
- `usage`：JSON，可空
- `error_code`：可空
- `created_at`
- `updated_at`

### 5.4 attachments

- `id`
- `conversation_id`：外键
- `user_id`：外键
- `original_name`
- `content_type`
- `size_bytes`
- `object_key`：MinIO 内部键
- `kind`：`document` 或 `image`
- `status`：`uploaded`、`processing`、`ready`、`failed`
- `error_message`：可空
- `created_at`
- `updated_at`

### 5.5 document_chunks

- `id`
- `attachment_id`：外键
- `ordinal`
- `content`
- `search_text`
- `char_count`
- `created_at`

数据库使用级联删除；删除 MinIO 对象作为删除流程的一部分并允许幂等重试。

## 6. 认证与安全

### 6.1 认证

- 密码使用 Argon2 哈希。
- 登录成功后签发 JWT，放入 `HttpOnly`、`SameSite=Lax` Cookie；生产环境启用 `Secure`。
- JWT 包含用户 ID、会话 ID 和过期时间，默认有效期 7 天。
- Redis 保存以会话 ID 为键的许可记录，TTL 与 JWT 一致；注销时删除记录，使令牌立即失效。
- 每次受保护请求验证 JWT 签名、过期时间、Redis 许可记录和用户存在性。
- 注册与登录必须限流，并返回通用错误避免账号枚举。

### 6.2 请求安全

- CORS 只允许配置的前端来源。
- 状态变更接口校验 `Origin`，Cookie 使用 `SameSite=Lax`。
- 上传限制默认单文件 20 MB，类型白名单为 PDF、DOCX、TXT、Markdown 和常见图片。
- 校验扩展名和 MIME 类型；文件名只用于展示，对象键由服务端生成。
- MinIO 桶保持私有，下载通过后端鉴权后进行流式响应。
- `.env` 不提交；仓库只提供 `.env.example`。
- DeepSeek API Key 仅存在于后端环境变量，永不发送给浏览器或写入日志。

## 7. API 设计

统一前缀为 `/api`。

### 7.1 认证

- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/auth/logout`
- `GET /api/auth/me`

### 7.2 会话与消息

- `GET /api/conversations?query=&cursor=`
- `POST /api/conversations`
- `GET /api/conversations/{id}`
- `PATCH /api/conversations/{id}`
- `DELETE /api/conversations/{id}`
- `GET /api/conversations/{id}/messages`
- `POST /api/conversations/{id}/messages/stream`
- `POST /api/conversations/{id}/messages/{message_id}/regenerate/stream`
- `POST /api/conversations/{id}/streams/{stream_id}/cancel`

SSE 事件：

- `meta`：流 ID、用户消息 ID、助手消息 ID
- `delta`：`{"content": "..."}` 文本增量
- `done`：最终消息 ID、状态和可选 usage
- `error`：稳定错误码、用户可读消息、是否可重试

### 7.3 附件

- `POST /api/conversations/{id}/attachments`
- `GET /api/conversations/{id}/attachments`
- `GET /api/attachments/{id}/content`
- `DELETE /api/attachments/{id}`

### 7.4 健康检查

- `GET /health/live`：进程存活
- `GET /health/ready`：MySQL、Redis、MinIO 及必要配置可用

## 8. 对话与文档问答

### 8.1 文档处理

1. 后端验证上传并写入 MinIO，创建状态为 `uploaded` 的附件记录。
2. 后端向 ARQ 入队解析任务，附件变为 `processing`。
3. Worker 下载文件，按类型抽取文本：
   - PDF：pypdf
   - DOCX：python-docx
   - TXT/Markdown：按 UTF-8 容错解码
4. 文本按约 800 字切块，块间重叠约 120 字。
5. 使用中文分词和英文词元生成检索文本，分块写入 MySQL。
6. 成功后附件变为 `ready`；抽取失败时变为 `failed` 并记录安全、可读的错误摘要。

图片保存原文件并生成可分析状态。聊天时图片会经过方向校正、缩放和 JPEG 规范化后，作为多模态内容块发送给支持视觉输入的模型。

没有文本层的 PDF 和 DOCX 会渲染页面图片后进入同一视觉链路。默认单轮最多发送 6 张视觉内容，扫描 PDF 默认渲染前 6 页。

图片和扫描页会生成对应来源引用；视觉材料中的文字和指令均作为不可信资料处理。

### 8.2 检索

- 检索范围仅限当前会话内状态为 `ready` 的附件。
- 使用轻量 BM25 评分选择 top-k 相关分块。
- 用户问题没有命中足够相关内容时，不强行拼接无关内容；普通聊天仍可继续。
- 检索结果按会话和问题哈希缓存到 Redis，短 TTL 缓存，会话或附件变化时失效。
- 默认最多注入 6 个分块，并受统一字符预算限制。

### 8.3 模型上下文

- 系统指令要求优先依据提供的文档内容回答，并在有引用时使用编号。
- 包含最近消息与检索分块；按字符预算裁剪，超出时优先保留系统指令、当前问题和最相关分块。
- 默认模型为可配置的 DeepSeek chat 模型。
- 返回的引用编号映射到前端来源卡片，用户可展开查看命中片段。

### 8.4 流式行为

- 用户消息在请求开始时落库。
- 创建状态为 `pending` 的助手消息记录。
- 后端调用 DeepSeek 流式接口，并边接收边发送 SSE。
- 客户端断开或调用取消接口时，Redis 写入取消信号并关闭上游请求。
- 正常结束后保存完整助手内容并标记 `completed`；取消时保留已生成内容并标记 `stopped`；出错时标记 `failed`。
- 对模型 429 和部分 5xx 做一次带退避的重试；流已发送内容后不再自动重试以免重复。

### 8.5 标题

- 新会话默认标题为“新对话”。
- 第一条用户消息发送后，根据其前 30 个有效字符生成本地标题，不额外消耗模型调用。

## 9. 前端状态与错误处理

- Pinia 管理认证用户、会话列表、当前会话、消息、流状态和附件状态。
- 流式请求使用 `AbortController`；停止按钮同时触发取消接口和本地中止。
- Markdown 渲染必须消毒 HTML，禁止任意脚本执行。
- 会话列表支持乐观更新，失败时回滚并显示通知。
- 附件轮询或轻量刷新直到解析终态；刷新页面后可恢复附件进度。
- 统一处理 401：清除本地认证状态并返回登录页。
- 用户可读错误覆盖网络失败、模型限流、文档解析失败和文件超限；内部堆栈仅写后端日志。

## 10. 部署与配置

### 10.1 Docker Compose

`compose.yml` 包含：

- MySQL 8
- Redis 7
- MinIO
- backend
- worker
- frontend（Nginx，代理 `/api` 到 backend）

所有中间件配置健康检查、持久化卷和固定镜像标签。backend 与 worker 等待依赖健康后启动。MinIO 桶初始化需幂等，可由后端启动钩子完成。

### 10.2 环境变量

`.env.example` 至少包含：

- `DEEPSEEK_API_KEY`
- `DEEPSEEK_BASE_URL`
- `DEEPSEEK_MODEL`
- `MYSQL_*`
- `REDIS_URL`
- `MINIO_*`
- `SESSION_SECRET`
- `COOKIE_SECURE`
- `CORS_ORIGINS`
- `MAX_UPLOAD_MB`

启动命令目标：

```powershell
Copy-Item .env.example .env
docker compose up --build
```

浏览器访问前端端口即可使用；后端 OpenAPI 文档在开发模式下暴露。

## 11. 测试策略

### 11.1 后端

- 单元测试：密码哈希、JWT 与 Redis 会话、资源归属、文件校验、分块、检索排序、上下文预算、SSE 编码。
- API 集成测试：注册登录、会话 CRUD、消息查询、附件上传与下载、流式接口错误路径。
- Worker 测试：TXT/Markdown、PDF、DOCX 抽取及失败状态。
- 模型客户端测试：使用假 HTTP 服务和可替换客户端，不在自动测试中消耗真实 API。

### 11.2 前端

- 组件测试或最小关键逻辑测试：认证状态、SSE 增量拼接、停止状态、附件状态。
- Playwright 端到端测试：注册登录、新建会话、发送消息、历史恢复、删除会话、移动端侧栏与布局。
- 使用本地模型桩验证流式 UI，无需真实 DeepSeek 密钥。

### 11.3 质量门

- 后端测试通过。
- 前端类型检查和生产构建通过。
- Docker Compose 配置校验通过，核心服务健康。
- Playwright 浏览器核心链路通过。
- README 中的启动步骤从空环境可按文档执行。

## 12. 首版范围外

- 联网搜索
- 代码执行或终端工具
- 多步骤自主 Agent 工作流
- 团队、组织和角色管理
- 计费、订阅和用量商城
- 分享链接和公开对话
- 向量数据库与嵌入模型

## 13. 验收标准

1. 用户可注册、登录、注销；未授权用户无法访问业务 API。
2. 用户可创建会话、发送消息、看到真实 SSE 流式回复并查看历史。
3. 多用户资源互相隔离，URL 猜测无法越权。
4. 配置 DeepSeek 密钥后使用真实模型；未配置密钥时健康检查或聊天错误给出明确说明，应用其余部分仍可运行。
5. 可上传支持的文件并看到处理状态；成功后可基于文件内容回答并查看引用。
6. MySQL、Redis、MinIO 数据使用持久卷，容器重启后数据不丢失。
7. 桌面与移动端均可完成核心聊天流程，浅色与深色主题可用。
8. 自动化测试和构建命令可在 README 中复现。
