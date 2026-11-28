# XIAOWEI

XIAOWEI 是一个可本地部署的多用户专家 Agent 平台。它提供注册审批、管理员运营后台、固定 4.1flash 模型网关、会话 Token 额度、滚动记忆、文档与图片问答、专家 Agent、Markdown 技能、内置工具、远程 MCP 工具以及浅色/深色草原主题。

## 界面预览

![XIAOWEI 登录界面](docs/screenshots/xiaowei-auth-light.png)

| 深色主题 | 移动端 |
| --- | --- |
| ![深色主题](docs/screenshots/chat-dark-desktop.png) | ![移动端](docs/screenshots/chat-light-mobile.png) |

登录与注册页见 [auth-light-desktop.png](docs/screenshots/auth-light-desktop.png)。

## 技术架构

```mermaid
flowchart LR
  Browser[Vue 3 SPA] --> Nginx[Nginx / 前端容器]
  Nginx --> API[FastAPI]
  API --> MySQL[(MySQL 8)]
  API --> Redis[(Redis 7)]
  API --> MinIO[(MinIO)]
  API --> Model[DeepSeek API]
  API --> Queue[ARQ 队列]
  Queue --> Worker[ARQ Worker]
  Worker --> MySQL
  Worker --> MinIO
```

MySQL 是会话、消息、附件和文档片段的唯一业务数据源。Redis 保存登录会话白名单、取消标记、限流、RAG 缓存和任务队列。MinIO 桶保持私有，文件下载统一经过后端鉴权。

## 前置条件

- Docker Desktop（含 Compose）
- 本地开发：Python 3.12、Node.js 24
- 可选：可用的 DeepSeek API Key

## 启动完整应用

```powershell
Copy-Item .env.example .env
# 在 .env 中填写 DEEPSEEK_API_KEY，或保持 DEEPSEEK_MOCK=true 使用演示回复
docker compose up -d --build
```

若 Docker CLI 不在 `PATH`，可使用：

```powershell
$docker = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe"
& $docker compose up -d --build
```

服务地址：

- 应用：`http://localhost:8080`
- OpenAPI：`http://localhost:8000/docs`
- MinIO Console：`http://localhost:9001`
- 就绪检查：`http://localhost:8080/health/ready`

首次打开应用后直接注册账号。账号只保存在本地 MySQL 数据卷中。

## 模型配置

- 系统模型固定为 `4.1flash`，不提供模型选择器。
- 真实模型：在管理后台保存兼容 OpenAI Chat Completions 的服务地址与 API Key，并保持 `DEEPSEEK_MOCK=false`。首次升级时，已有的 `DEEPSEEK_API_KEY` 会加密导入运行时配置。
- 图片理解：所配置的 `4.1flash` 服务必须支持图片输入。
- 视觉限制：默认每轮最多 6 张图片、长边 2048 px、JPEG 质量 85。
- 扫描 PDF：默认渲染前 6 页，分辨率 160 DPI。
- 演示与自动化测试：设置 `DEEPSEEK_MOCK=true`，回复固定为“这是本地演示回复。”。
- API Key 只在后端读取，不会发送给浏览器或写入日志。

## 初始管理员

首次部署时可通过 `.env` 中的 `BOOTSTRAP_ADMIN_EMAIL`、`BOOTSTRAP_ADMIN_PASSWORD` 和 `BOOTSTRAP_ADMIN_DISPLAY_NAME` 创建第一个管理员。这些值只在系统中没有任何管理员时生效，不会覆盖或提权已有账号；管理员创建完成后建议从环境中移除初始密码。

也可以在数据库结构已迁移后使用：

```powershell
cd backend
..\.venv\Scripts\python.exe -m app.cli create-admin --email admin@example.com --display-name Administrator --password "replace-with-a-strong-password"
```

部署时必须设置 `SECRET_ENCRYPTION_KEY`（至少 32 个随机字符）。模型 API Key 使用 AES-GCM 加密后写入数据库；如果之后更换该主密钥，已有凭据将无法解密，需要由管理员重新保存。

## Agent、技能与 MCP

- 默认 Agent “琦琦”对所有启用用户开放，不能删除、改名或停用。
- 管理员可创建专家 Agent，并向已启用用户分配访问权限。
- Agent 修改不保留版本，保存后会影响该 Agent 所有后续消息；会话绑定的 Agent 在创建后不可更改。
- 技能是 Markdown 指令，通过 `load_skill` 按需加载。
- 内置工具只来自服务端白名单；`document_search` 仅检索当前会话的已索引附件。
- MCP 仅支持远程 Streamable HTTP。生产环境应使用 HTTPS；`MCP_ALLOW_PRIVATE_TARGETS=false` 会阻断回环、私网、链路本地和云元数据地址。
- MCP 工具默认按“副作用”处理，必须由用户在 5 分钟内明确批准后才会执行一次。管理员可将已知只读工具改为 `read_only`。

## 文件支持

- 文档：PDF、DOCX、TXT、Markdown
- 图片：PNG、JPG/JPEG、WEBP、GIF
- 单文件上限：20 MB

文档由 ARQ Worker 异步抽取并按约 800 字切块、120 字重叠。普通图片和没有文本层的 PDF、DOCX 会以视觉内容送入多模态模型。图片发送前会校正方向、缩放并转换为 JPEG。

模型服务需要兼容 OpenAI Chat Completions 的多模态 `content` 数组。图片通过 Base64 Data URL 发送；原始文件仍保存在私有 MinIO 中，不会生成公开链接。

## 本地开发

后端：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
Set-Location backend
..\.venv\Scripts\alembic.exe upgrade head
..\.venv\Scripts\uvicorn.exe app.main:app --reload
# 另开终端运行文档 Worker
..\.venv\Scripts\arq.exe app.worker.tasks.WorkerSettings
```

前端：

```powershell
npm install --prefix frontend
npm run dev --prefix frontend
```

Vite 将 `/api` 与 `/health` 代理到 `http://localhost:8000`。

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v
npm test --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
docker compose config --quiet
```

Playwright 验收测试需要先启动 Compose 栈，并确保后端使用确定性模型模式：

```powershell
$env:DEEPSEEK_MOCK = "true"
npm run test:e2e --prefix frontend
```

HTML 报告写入 `frontend/playwright-report/`，失败时的 trace 与截图写入 `frontend/test-results/`。

验收覆盖：

- 注册、流式回复、刷新后恢复历史
- 390 px 移动端侧栏与输入区
- Markdown 上传、异步索引、文档引用展开和刷新恢复
- 图片、扫描 PDF 和图片型 DOCX 的视觉问答与引用

## 持久化与重置

Compose 创建三个命名卷：

- `astra-chat_mysql_data`
- `astra-chat_redis_data`
- `astra-chat_minio_data`

停止服务不会删除数据：

```powershell
docker compose down
```

只有在确认要清空全部本地数据时，才执行以下命令；它会永久删除对话、用户、上传文件和缓存：

```powershell
docker compose down -v
```

## 常见问题

- Docker daemon 未运行：先启动 Docker Desktop，再执行 `docker version`。
- MySQL 端口冲突：修改 `.env` 中的 `MYSQL_PORT`，或停止占用 3306 端口的服务。
- MinIO 凭据错误：确认 `MINIO_ROOT_USER`、`MINIO_ROOT_PASSWORD` 与 `.env` 一致。
- 未设置模型 Key：健康检查仍可通过，聊天会返回明确的“未配置模型”提示。
- 登录后立即 401：确认通过 `http://localhost:8080` 或 `http://localhost:5173` 访问，并检查 `CORS_ORIGINS` 是否包含当前来源。
