# NexusDesk Docker 部署

需要 Docker（Linux 容器）。部署包和源码方式还需要 `docker compose`。

## 选择环境变量模板

按启动方式选用同目录的 `.env.example`。保留已有 `.env`，只补需要的配置。注释行是可选示例，取消注释前先核对值。

| 模板目录 | 适用范围 |
|---|---|
| 仓库根目录、`backend/` | 本地 Compose 依赖与本地 API 分别配置。更改数据库密码时同步更新 API 连接串。 |
| `frontend/`、`frontend-workspace/` | 在对应目录复制为 `.env.development`，修改后重启 Vite。`VITE_` 变量对浏览器可见，请勿填入密钥。 |
| `deploy/quickstart/` | Compose 的 `app` 服务内置工作台，沿用 `NEXUSDESK_PORT`。 |
| `deploy/demo/` | 直接运行独立 Demo Compose 时使用。部署包优先使用随包提供的 `release.env`。 |
| `deploy/production/` | 生产镜像、运行参数和可选配套服务。部署脚本的 `NEXUSDESK_ENV_FILE` 在启动脚本前通过 shell 设置。 |
| `deploy/knowledge/` | 单独启动知识库依赖前填写 PostgreSQL 和 MinIO 凭据。 |

### 基础初始化与演示数据

部署初始化和运行时启动只执行**基础初始化**：等待数据库、执行 Alembic 迁移、创建默认管理员、生成凭据密钥，并在生产 `migrate` 时检查已配置的存储。它不写入任何业务示例。

历史演示数据初始化入口、示例数据集和 `seed_demo` 命令均已移除，旧环境变量 `AGENT_SEED_WORKSPACE_DEMO` 不再生效。无论生产、Quickstart、独立 Demo 还是本地开发，都不会再自动或手动导入这批旧演示数据。官方资源和业务案例将由新的资源加载器按需安装（建设中）。

代码清除不会删除数据库中已经存在的旧演示数据；需要空库时请重置数据库。

## 选择部署方式

| 模式 | 管理控制台 `/` 和工作台 `/workspace/` | API 和 Worker | HTTPS |
|---|---|---|---|
| 独立 Demo | 同一容器，内置 PostgreSQL | 同一容器 | 自签证书 |
| Quickstart Compose | `app` 容器，PostgreSQL 单独运行 | `app` 容器 | 自签证书 |
| 生产 | `web` 提供控制台并转发到 `workspace` | `api` 和各 Worker 分开运行 | 边缘代理 |

体验环境默认工作台入口为 <https://localhost:8080/workspace/>。改用其他端口时，控制台和工作台一起切换。

### 生产请求路径

```mermaid
flowchart LR
    Browser[浏览器] -->|HTTPS| Edge[边缘代理]
    Edge -->|HTTP| Web[web:8080]
    Web -->|/| Console[管理控制台静态文件]
    Web -->|/workspace/| Workspace[workspace:8080]
    Web -->|/api/| API[api:8000]
```

### 镜像与构建目标

从源码构建时，在仓库根目录使用 `docker build --target <目标> .`。下表中的标签对应 CD 发布流程。

| 镜像 | 根 Dockerfile 目标 | 用途 |
|---|---|---|
| `nexusdesk-quickstart:latest` 或 `nexusdesk-quickstart:<SHA>-standalone` | `demo-standalone` | 独立 Demo |
| `nexusdesk-quickstart:<SHA>` | `quickstart` | Compose 的 `app` 服务 |
| `nexusdesk-web` | `web` | 生产控制台及请求转发 |
| `nexusdesk-workspace` | `workspace` | 生产工作台静态文件 |
| `nexusdesk-backend` | `backend` | 生产 API、迁移和 Worker |

## 体验 · 单镜像

在有 Docker 的机器上直接执行：

```sh
docker pull docker.io/groundedcore/nexusdesk-quickstart
docker run -d --name nexusdesk-demo --stop-timeout 75 -p 127.0.0.1:8080:8080 -v nexusdesk-demo-data:/data docker.io/groundedcore/nexusdesk-quickstart
```

打开 <https://localhost:8080>，用 `admin / nexusdesk` 登录。体验使用自签名证书，请仅在本机访问。

```sh
docker logs --tail 100 nexusdesk-demo
```

## 使用发布部署包

从 [GitHub Releases](https://github.com/GroundedCoreAI/nexusdesk/releases) 下载 `nexusdesk-docker-vX.Y.Z.zip`。解压后，在包含 `nexusdesk` 和 `nexusdesk.ps1` 的 `nexusdesk-docker` 目录执行下面的命令。若镜像仓库要求登录，先执行 `docker login ghcr.io`。

<a id="demo-from-the-deployment-archive"></a>

### 体验 · 部署包

Linux/macOS：

```sh
sh nexusdesk demo
```

Windows PowerShell：

```powershell
.\nexusdesk.ps1 demo
```

打开 <https://localhost:8080>，用 `admin / nexusdesk` 登录。若单镜像体验已占用 8080，改用以下命令，并打开 <https://localhost:8082>。

```sh
NEXUSDESK_DEMO_PORT=8082 sh nexusdesk demo
```

```powershell
$env:NEXUSDESK_DEMO_PORT = '8082'
.\nexusdesk.ps1 demo
```

<a id="production-from-the-deployment-archive"></a>

### 生产 · 部署包

Linux 推荐用于生产：

```sh
sh nexusdesk init && sh nexusdesk doctor && sh nexusdesk deploy
```

Windows PowerShell：

```powershell
$ErrorActionPreference = 'Stop'
.\nexusdesk.ps1 init
.\nexusdesk.ps1 doctor
.\nexusdesk.ps1 deploy
```

默认内置 PostgreSQL。打开 <http://localhost:8081>，用 `admin` 和 `deploy/production/.env` 中的 `AGENT_INITIAL_ADMIN_PASSWORD` 登录，首次登录按提示改密。对外访问请由 HTTPS 反向代理接入，具体做法见[生产环境 HTTPS 接入](#production-https-entry)。

初始化只生成数据库、管理员和 API 所需的独立凭据，其余参数继承生产模板。已有文件不会被覆盖。部署初始化只执行基础初始化，不导入演示数据。部署前运行数据库迁移。管理员可在系统设置中调整对话与运行、记忆管理、监控与告警、数据管理和 Skill 管理共 65 项参数，详见[系统参数清单](../docs/requirement/system-settings/catalog.md)。

**已有部署升级**

先备份 `.env`，完成数据库迁移后再启动 API 和 Worker。页面中的租户配置优先，未设置的参数继承部署环境变量，其次使用代码默认值。恢复默认会清除该组页面覆盖值。

对照清单检查旧环境变量。与代码默认值相同的运行参数可以移除。自定义值请先在页面保存并核对，再从部署文件移除。工具并发的部署值同时是进程资源上限，需要高于默认上限时请保留 `AGENT_TOOL_CONCURRENCY` 并重新部署。缩短数据保留期可能永久清除历史记录，配置回滚无法恢复已删除的数据。

**外接 Milvus 和 S3（可选）**

在 `deploy/production/.env` 中按需追加对应的一组，源码启动后端时写入 `backend/.env`。替换地址和凭据，保存后重新部署应用或重启源码进程。请勿提交真实凭据。

```dotenv
# 切换向量后端后需重新发布已向量化的知识库。未开启认证时省略 TOKEN
AGENT_KNOWLEDGE_VECTOR_BACKEND=milvus
AGENT_MILVUS_URL=http://milvus.example.com:19530
AGENT_MILVUS_TOKEN=REPLACE_ME

# S3 兼容对象存储，使用已创建的存储桶
AGENT_KNOWLEDGE_S3_ENDPOINT=https://s3.example.com
AGENT_KNOWLEDGE_S3_BUCKET=agent-knowledge
AGENT_KNOWLEDGE_S3_ACCESS_KEY=REPLACE_ME
AGENT_KNOWLEDGE_S3_SECRET_KEY=REPLACE_ME
```

中间件定义集中在 `deploy/production/compose-mid.yaml`，按 `postgres`、`minio`、`milvus` 三个 profile 选择启动。使用 `--bundled` 时，脚本会同时启用这三个 profile，并生成本次部署专用的环境文件覆盖上面两组连接参数；只内置 PostgreSQL 时按 `NEXUSDESK_DATABASE_MODE=bundled` 仅启用 `postgres` profile。请在生产 `.env` 设置 `MINIO_ROOT_USER` 和 URL 安全的随机密码 `MINIO_ROOT_PASSWORD`，可通过 `KNOWLEDGE_S3_BUCKET` 修改默认桶名。

外部镜像部署（`--pull`）需设置 `NEXUSDESK_IMAGE_REGISTRY` 和 `NEXUSDESK_VERSION`。

使用外部 PostgreSQL 时，在 `init` 之后、`deploy` 之前编辑同一个 `.env`，将 `NEXUSDESK_DATABASE_MODE` 改为 `external`，并将 `AGENT_DATABASE_URL` 改为实际连接串。

```sh
docker ps -a --filter "label=com.docker.compose.project=nexusdesk-production"
docker compose --env-file deploy/release.env --env-file deploy/production/.env -f deploy/production/compose.yaml logs --tail 100 migrate api web workspace
```

首次升级到含工作台的版本时，请同步更新 Compose 文件和部署脚本。使用 `--pull` 时，先确认镜像仓库中 `nexusdesk-web`、`nexusdesk-workspace` 和 `nexusdesk-backend` 都有目标版本。若设置了 `NEXUSDESK_WORKSPACE_IMAGE`，完整镜像名会覆盖默认仓库和版本，升级与回滚时都要检查该值。资源限制可通过 `NEXUSDESK_WORKSPACE_MEM_LIMIT`（默认 `128m`）和 `NEXUSDESK_WORKSPACE_PIDS_LIMIT`（默认 `64`）调整。

升级前备份 PostgreSQL 和凭据卷，保留原配置与主密钥。数据库迁移失败时，恢复需使用升级前备份。

<a id="production-https-entry"></a>

## 生产环境 HTTPS 接入

生产镜像中的 `web` 容器只监听 `8080` 明文，**自身不含任何 TLS 配置**，这是有意设计：证书、HSTS 与安全响应头都由宿主机上的边缘代理负责（见 `deploy/production/nginx.conf` 注释）。容器依赖 `X-Forwarded-Proto` 判断真实协议，边缘代理必须显式传入 `https`，否则后端生成的跳转链接与 OAuth 回调地址会回落到 `http`。

Workspace 是独立的 `workspace` 容器，但它**不映射宿主机端口**。`web` 容器中的 nginx 负责把同一域名下的 `/workspace/` 反向代理到这个容器，因此访问地址是 `https://<域名>/workspace/`，不需要独立端口或第二套证书。

### 保持容器只监听回环

`.env` 默认 `NEXUSDESK_BIND=127.0.0.1`，`web` 只映射到 `127.0.0.1:${NEXUSDESK_PORT}`。**不要为对外访问把它改成 `0.0.0.0`**：那会让管理后台以明文直接暴露公网，并绕过边缘代理的 TLS 与安全响应头。

### 放通安全组

边缘代理需要监听 `80`（ACME 校验与跳转）和 `443`。云厂商默认安全组通常只放通 `22`，需在控制台为实例放通：

| 协议 | 端口 | 来源 |
| --- | --- | --- |
| TCP | 80 | 0.0.0.0/0 |
| TCP | 443 | 0.0.0.0/0 |

宿主机防火墙同样要放通（`ufw` 默认关闭；启用时执行 `sudo ufw allow 'Nginx Full'`）。只放通 80 而未放通 443 时，浏览器会被 301 重定向到打不开的 HTTPS 地址。

### 配置边缘代理

以下宿主机 nginx 配置与 `deploy/production/nginx.conf` 的约定一致：透传 `X-Forwarded-Proto`、不对流式响应做缓冲、保留 ACME 挑战路径。示例假设 `web` 映射在 `127.0.0.1:18081`（即 `NEXUSDESK_PORT=18081`），请换成实际值。

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 80;
    server_name nexusdesk.example.com;

    location /.well-known/acme-challenge/ {
        root /var/www/html;
        default_type text/plain;
    }

    location / {
        return 301 https://$host$request_uri;
    }
}

server {
    listen 443 ssl http2;
    server_name nexusdesk.example.com;

    ssl_certificate     /etc/nginx/ssl/nexusdesk.crt;
    ssl_certificate_key /etc/nginx/ssl/nexusdesk.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1d;
    ssl_session_tickets off;

    # 换成可信证书后再启用 HSTS：证书不匹配时提前开启会把浏览器锁死在 HTTPS。
    # add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options SAMEORIGIN always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;

    server_tokens off;
    client_max_body_size 100m;
    client_body_timeout 60s;
    keepalive_timeout 75s;

    # 与 web 容器保持一致：/api 的 SSE 响应不能被本层缓冲，否则聊天流式输出会卡住。
    proxy_http_version 1.1;
    proxy_set_header Host              $host;
    proxy_set_header X-Real-IP         $remote_addr;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Host  $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header Upgrade           $http_upgrade;
    proxy_set_header Connection        $connection_upgrade;

    proxy_buffering off;
    proxy_cache off;
    proxy_connect_timeout 10s;
    proxy_read_timeout 650s;
    proxy_send_timeout 650s;

    location / {
        proxy_pass http://127.0.0.1:18081;
    }
}
```

写入 `/etc/nginx/sites-available/nexusdesk` 并启用后校验生效：

```sh
sudo ln -sf /etc/nginx/sites-available/nexusdesk /etc/nginx/sites-enabled/nexusdesk
sudo nginx -t && sudo systemctl reload nginx
```

### 证书

**已有域名**：用 Let's Encrypt 签发，续期由 certbot 定时任务自动处理（上面的 ACME 路径即为它预留）：

```sh
sudo apt-get install -y certbot python3-certbot-nginx
sudo certbot --nginx -d nexusdesk.example.com --redirect --agree-tos -m ops@example.com
```

**只有 IP、尚无 DNS 记录**：Let's Encrypt 不为裸 IP 签发证书，只能先用自签证书过渡，此时浏览器会提示不受信任，需手动信任或导入自签 CA。**不要长期用于正式生产。**

```sh
sudo mkdir -p /etc/nginx/ssl
sudo openssl req -x509 -nodes -newkey rsa:2048 -sha256 -days 825 \
  -keyout /etc/nginx/ssl/nexusdesk.key \
  -out    /etc/nginx/ssl/nexusdesk.crt \
  -subj   "/CN=nexusdesk.example.com" \
  -addext "subjectAltName=DNS:nexusdesk.example.com"
```

### 验证

```sh
curl -sI http://nexusdesk.example.com | head -3                      # 期望 301 跳到 https
curl -s  https://nexusdesk.example.com/healthz                       # 期望 200 且返回 ok
curl -sI https://nexusdesk.example.com/ | head -3                    # 期望 200
echo | openssl s_client -connect nexusdesk.example.com:443 2>/dev/null \
  | grep -E 'Protocol|Cipher'                                        # 期望 TLSv1.2 或 TLSv1.3
```

单独验证工作台。根路径的 `/healthz` 只检查 `web`，无法确认工作台是否可用。

```sh
curl -sSI https://nexusdesk.example.com/workspace          # 301，Location 为 /workspace/ 或同源 HTTPS 地址
curl -fsSI https://nexusdesk.example.com/workspace/        # 200
curl -fsS https://nexusdesk.example.com/workspace/healthz  # 生产环境返回 ok
```

在浏览器确认工作台界面已加载，刷新工作台子页面后应仍显示工作台。Quickstart 和 Demo 没有独立的工作台健康检查，请直接验证页面和静态资源。

| 现象 | 排查步骤 |
|---|---|
| 工作台返回 502 | 检查 `workspace` 容器健康状态、`web` 日志及容器内 `workspace:8080` 的连通性。 |
| 页面空白或显示控制台 | 在浏览器网络面板检查 `/workspace/assets/` 下的 JS 和 CSS 是否返回正确内容。确认镜像包含工作台。 |
| 刷新子页面返回 404 | 检查生产 `workspace.nginx.conf` 的 `/index.html` 回退或 Quickstart 模板的 `/workspace/index.html` 回退。 |
| 跳转到内部端口 | 检查 `/workspace` 返回的 `Location`、边缘代理的重定向规则和 `web` 的 `absolute_redirect off`。 |
| 拉取镜像失败 | 检查仓库登录状态、版本标签和 `NEXUSDESK_WORKSPACE_IMAGE` 覆盖值。 |

反向代理与应用日志不应记录 `Authorization`、token 响应或 OAuth 回调查询参数。

### 与体验镜像的差异

`nexusdesk-quickstart` 与 `nexusdesk demo` 会在容器启动时生成自签证书并直接监听 TLS（见 `deploy/quickstart/nginx.conf.template`），因此可直接打开 `https://localhost:8080`。**生产 `web` 镜像不含 TLS**，两者的访问方式不可互相照搬。

## 快速体验：无需模型密钥

从源码构建时，在仓库根目录运行：

```sh
sh nexusdesk quickstart
```

```powershell
.\nexusdesk.ps1 quickstart
```

打开 <https://localhost:8080>，用 `admin / nexusdesk` 登录。

Quickstart 和独立 Demo 镜像都内置了 Workspace。默认访问 <https://localhost:8080/workspace/>，由同一个 nginx 提供静态文件，无需启动额外容器或开放新端口。

### Codex CLI：镜像内置，默认可用

`quickstart` / `demo` 镜像自带固定版本的 Codex CLI
（`/opt/nexusdesk/codex/bin/codex`，构建期校验版本号与 `codex exec --ephemeral`），
默认信任租户 `local`，版本白名单与镜像内置版本一致。Worker 通过 CLI 和工作目录能力探测并上报心跳后，管理端才会显示可用。

本地开发使用默认 API 入口、`development` 环境及内嵌 Worker 时，启动阶段会从 PATH 查找 Codex，
自动补齐未配置的版本、当前租户和本地主机标识。显式设置的白名单（包括空数组）优先。
生产和独立 Worker 需要显式配置受信任的路径、版本、租户和执行主机标识。

Windows 原生环境可以探测 CLI，但执行宿主依赖 POSIX 目录隔离。请在 Docker 或 WSL 的 Linux 文件系统中运行 Worker。

- 关掉 Codex：清空两份白名单（`AGENT_CODEX_ALLOWED_VERSIONS=[]` 或
  `AGENT_CODEX_TRUSTED_TENANTS=[]`）——空名单等于「谁都不信」，比记一个开关更难配错。
- 真跑一轮仍需要模型方案（连接 + `tool_calling` + `codex_wire_api=responses` + 凭据引用）：
  默认 `AGENT_MODEL_BACKEND=demo` 是 mock，未配连接的 Run 会被拒。
- 升级镜像内 CLI：修改 `Dockerfile` 的 `ARG CODEX_CLI_VERSION`，同时同步两处白名单
  （`deploy/quickstart/compose.yaml` 与 `deploy/production/.env.example`，有测试锁住三者一致）。
- Codex 的工具调用由内置 `bwrap` 沙箱执行，需要非特权 user namespace；Docker 默认 seccomp 会拦截，
  表现为命令一律报 `bwrap: No permissions to create a new namespace`。`deploy/quickstart/compose.yaml`
  给 `app` 配了 `seccomp:unconfined`，体验环境可直接执行本地命令；生产模板仍保持默认 seccomp，
  如需在生产开启工具执行，应改用只放行 userns 的定制 profile 并按部署加固流程审批。
- 生产模板同样默认开通：`deploy/production/.env.example` 写满两份名单、
  内存抬到 1 GiB 下限，`runtime-worker` 由 `NEXUSDESK_RUNTIME_HOST_ID` 装配 Host（Host 没有开关，只有这一个标识）。
  生产是「API 与执行根分容器」拓扑，Host 只在 `runtime-worker` 上，所以 API 与执行能力的
  关系是这样分开的：**能否注册/校验** 只取决于部署事实（版本白名单 + 信任租户），
  **能否真的拉起子进程** 才要求本进程持有 Host。于是员工配置里能否选到 Codex，取决于
  `runtime-worker` 的心跳：`/agents/config-schema` 会查 `runtime_worker_probes`，只有在
  45 秒内上报过 `cli_verified` 的 worker 存在时才返回可用，否则返回兼容机读码
  `no_verified_worker`（面板「系统设置 → 执行引擎」同一判定）。
  - 由此带来的行为：`runtime-worker` 未启动或刚重启时，Codex 选项会短暂置灰（探针最长
    60 秒重探一次、心跳 15 秒一次），属预期而非故障。
  - 保存/发布**不受心跳影响**：worker 掉线时仍可编辑与发布 Codex 配置，`Run` 会在真正
    执行时失败，而不是让控制台连配置都改不了。
  - 注意探针行的 `tenant_id` 是 worker 自己的 `AGENT_TENANT_ID`。生产默认单租户
    （`local`）；若将来多租户共用一个 `runtime-worker`，其他租户查不到心跳，会一直不可用。

## Work plan scheduler

Demo and Quickstart embed the scheduler in the API using `AGENT_EMBEDDED_WORKER=true`. Production Compose pins this setting to false and starts one `scheduler-worker` after migration using the existing backend image. The scheduler needs neither a published port nor a Runtime Host execution directory. Its initial limits are 0.5 CPU and 512 MiB. Tune them with `NEXUSDESK_SCHEDULER_WORKER_CPUS` and `NEXUSDESK_SCHEDULER_WORKER_MEM_LIMIT`.

1. Drain older schedulers and apply migrations through `0126_automation_guardrails` before enabling work plans. Upgrade all replicas before allowing employee or collaborative plans. Older schedulers can ignore queue order, session binding or submit collaborative plans to the lead alone. Keep API and worker on the same build and environment. Existing production launchers include the scheduler in their stop and start lists.
2. Keep `AGENT_TASK_AUTOMATION_ENABLED=false` until unattended use is approved. Disabled production containers remain healthy in standby and do not consume work. The API does not embed a fallback scheduler in production.
3. Configure the approved UUID-to-version map in `AGENT_TASK_AUTOMATION_EXECUTORS` in the environment file. Include the lead and every assigned contributor for collaboration. Enable the master switch on all participating services together. Acceptance events also require `AGENT_TASK_AUTOMATION_EVENTS_ENABLED=true`. Restart services after changing settings. Never grant broader tool access as a workaround for a blocked plan.
4. AGENT_SCHEDULER_POLL_SECONDS sets a recovery ceiling of 30 seconds by default (1–60). Existing explicit settings still apply. PostgreSQL notifications, scheduled times and retries can interrupt the wait. Use a direct or session-pooled PostgreSQL connection for LISTEN. The durable queue remains recoverable when notifications are missed. Each round materializes up to 50 due plans and attempts up to 50 admissions (AGENT_SCHEDULER_BATCH_SIZE, 1–500). Admission uses the shared team lock, so more replicas provide redundancy with limited dispatch throughput gains.
5. Check scheduler-worker container health, the scheduler role heartbeat and scan freshness. GET `/api/v1/task-plans/metrics` shows the authenticated owner's backlog and UTC-day decision counts. Inspect the history run and conversation IDs for employees and the team task ID for collaborations. A healthy scheduler can still encounter a restricted executor or a busy runtime.

For rollback, pause affected plans while the API is available, disable automation across the deployment and stop the dedicated scheduler before restoring a compatible API. Downgrade to 0124 is blocked when plans or history use explicit busy policies. Downgrade to 0123 is blocked if plans or history use existing or dedicated sessions. Downgrade to 0122 is blocked when any employee or collaborative plan exists, including archived plans. Keep the plan tables. Reconcile queued occurrences before resuming. Queue and coalesce can resume previously recorded on-time work after 30 minutes. Other policies skip expired occurrences. Existing admitted work remains under normal runtime controls.
