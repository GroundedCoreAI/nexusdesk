# NexusDesk Docker 部署

## Install NexusDesk from a release

Install Docker. The deployment archive also requires the Docker Compose plugin.
Download `nexusdesk-docker-vX.Y.Z.zip` from the matching GitHub Release and extract
it where you plan to keep the deployment configuration. The archive pins the
Demo, Backend and Web images by digest. It does not include the application
source tree. If registry access requires authentication, run `docker login ghcr.io`
before deploying.

### Demo with one Docker command

The default `latest` tag tracks the latest verified integration build. To pin a release, use its Demo image reference from `deploy/release.env`.

```sh
docker pull docker.io/groundedcore/nexusdesk-quickstart
docker run -d --name nexusdesk-demo --stop-timeout 75 \
  -p 127.0.0.1:8080:8080 -v nexusdesk-demo-data:/data \
  docker.io/groundedcore/nexusdesk-quickstart
```

Open <https://localhost:8080> after the container becomes healthy and sign in with
the public Demo account (`admin` / `nexusdesk`). The single container runs
PostgreSQL, the app, and the business mock. It uses a self-signed certificate and
a simulated model. Keep the Demo endpoint on loopback when using the public account.
Use `docker logs nexusdesk-demo` to follow startup. Reuse the named volume to
preserve data when recreating the container.

### Demo from the deployment archive

From the extracted directory, run `sh nexusdesk demo` on Linux or macOS, or
`.\nexusdesk.ps1 demo` in PowerShell. Compose launches the same standalone
image and manages its own project and named volume. Set `NEXUSDESK_DEMO_PORT`
before starting if port 8080 is already in use. The two Demo entry points use
different volumes by default.

### Production from the deployment archive

Run these commands from the extracted directory on the Docker host:

```sh
sh nexusdesk init
sh nexusdesk doctor
sh nexusdesk deploy
```

Use `.\nexusdesk.ps1 init`, `.\nexusdesk.ps1 doctor`, and
`.\nexusdesk.ps1 deploy` with PowerShell. Linux is the primary production host.

`init` creates `deploy/production/.env` with generated credentials and leaves
an existing file intact. It configures an internal PostgreSQL instance and
binds the web port to `127.0.0.1:8081`. To use an external PostgreSQL server,
set `NEXUSDESK_DATABASE_MODE=external` and configure `AGENT_DATABASE_URL` in
that file. Configure a trusted HTTPS reverse proxy before exposing the web
endpoint. Keep the database password, connection URI, and initial administrator
password private. The generated credential is only applied to the historical
initial administrator password while it is still awaiting first login.

`doctor` validates the Compose configuration and checks for unresolved
placeholders. `deploy` pulls images, starts the internal database when selected,
runs migrations, and starts the separate application services. Sign in as
`admin` using `AGENT_INITIAL_ADMIN_PASSWORD` on the first installation and
change it when prompted. The production defaults enable the existing official
industry, skill, and service application seeds, with the mock business service
and synthetic memory seed disabled.

Source checkouts retain `quickstart` and the source-build production path.
The archive is produced after the release commit's images are published.


提供两容器快速体验与独立 Worker 生产拓扑。需要 Docker Engine / Docker Desktop（Linux 容器模式）与支持 `--wait` 的 Docker Compose v2。首次启动需要联网拉取镜像与构建依赖；后续可保留镜像离线启动。已在 Linux Docker 主机完成镜像构建与两套拓扑启动验证，范围见 [部署验证记录](validation-20260923.md)。

## 快速体验：无需模型密钥

在仓库根目录执行：

```sh
sh nexusdesk quickstart
```

Windows PowerShell：

```powershell
.\nexusdesk.ps1 quickstart
```

启动成功后访问 https://localhost:8080。仅启动 `app`、`postgres` 两个容器。数据库不映射宿主机端口，Web 默认绑定 `127.0.0.1`（可用 `NEXUSDESK_BIND` 覆盖）。登录页已预填内置账号 admin / nexusdesk，直接点“登录”即可进入（该环境不强制改密）。体验入口不注入任何身份，未携带凭据的请求会被 API 直接拒绝；但默认口令是公开的，放开绑定时仍请用安全组/防火墙把端口限制为可信 IP。

### 体验模式的 HTTPS

体验模式以 HTTPS 提供页面，证书在容器启动时生成，放在数据卷的 `/data/tls`：一套私有 CA（`ca.crt`）加一张由它签发的服务器证书。这样即使通过局域网地址访问，页面也处于安全上下文；`localhost` 与 `127.0.0.1` 本身已满足该条件，HTTPS 主要解决的是 IP 或内网域名访问的场景。

证书是自签的，首次访问浏览器会提示不受信任。把 `ca.crt` 导入系统或浏览器信任库后提示即消失：

```sh
docker compose -f deploy/quickstart/compose.yaml cp app:/data/tls/ca.crt ./ca.crt
```

用局域网 IP 或内网域名访问时，还要让证书覆盖该地址，否则导入 CA 之后仍会提示名称不匹配：

```sh
NEXUSDESK_TLS_HOSTS=192.168.1.50,nexusdesk.test sh nexusdesk quickstart
```

主机列表变化、或服务器证书临近过期时，服务器证书会自动重签，CA 保持不变，已导入的 `ca.crt` 无需重新导入。只有 CA 本身缺失或过期才会重新生成，那时需要重新导入一次。不建议配置 HSTS：同一主机上退回明文 HTTP 会变得麻烦。这套证书只用于体验与验证，生产请按下一节在外层终止 TLS。

体验入口从 HTTP 改为 HTTPS 后，测试嵌入聊天时承载它的页面也必须是 HTTPS，否则浏览器会按混合内容拦截 iframe。本地直接用 `https://localhost:8080/embed/<appId>` 打开不受影响。

如果此前在体验环境配置过企业身份或嵌入应用，数据库里保存的“平台公开地址”仍是 `http://`，登录时校验来源会不通过。把开放平台中登记的地址改成实际访问的 `https://` 地址即可。

应用容器使用 tini 与 Supervisor 管理 Nginx、API（含 Runtime Worker）、知识库 Worker；子进程自动重启，无法恢复的子进程失败将停止容器。首次执行数据库迁移、初始化主密钥、幂等导入演示数据、独立行业案例（9 个知识库、18 个 Agent 草稿、36 篇虚构案例文档），以及基于首个已发布 Agent 的不可变服务应用示例；再次启动保留数据，示例 seed 不会覆盖已存在的示例或用户复制后的应用。案例 Agent 自动绑定演示 Chat 方案，可在 Agent 管理页用“仅看案例”筛选。quickstart 还会幂等生成一套覆盖执行平台阶段 0–6 的合成演示数据（发布/草稿 Agent、三种终态 Run、事件/Outbox、配置快照、清理失败样本、凭据元数据与审计），生产 `migrate` 不安装；详见[执行平台示例](../docs/guides/execution-platform-examples.md)。部署自动初始化本地管理员 admin / nexusdesk；体验模式不强制首次改密（`AGENT_REQUIRE_PASSWORD_CHANGE=false`），用该账号直接登录。quickstart 镜像在构建时传入 `VITE_PREFILL_LOGIN=true`，登录页因此预填该公开演示账号；普通 `npm run build` 与生产镜像不传该参数，登录页保持空白，不会把口令写进产物。Nginx 只原样透传 `Authorization` 头，不注入身份。启动时仍会生成一个本地服务令牌持久化在数据卷中，供运维用登录页的“服务令牌”入口应急登录，它不写入前端资源或启动输出。

“执行治理”面板的围栏拒绝、用量冲突、回放缺口、解析诊断、Outbox 待处理错误与凭据吊销审计默认由 quickstart 在每次启动时幂等写入一组带 `[演示]`/`execution_demo_governance_` 标记的合成演示数据，方便直接查看代表性行；如需保持健康空面板，可设置 `NEXUSDESK_SEED_EXECUTION_GOVERNANCE_DEMO=false` 后再启动。该 seed 幂等、保留人工修改，只写入合成行，不含真实密钥，也不构成验收证据。生产 `migrate` 默认不安装（`AGENT_SEED_EXECUTION_GOVERNANCE_DEMO` 默认 `false`，属于运维主动选择）。

进入“服务应用”选择任一标准案例并复制为自己的应用，完成连接凭据和发布后再通过客户渠道测试：

1. 复制标准案例并确认绑定的 Agent 与版本。
2. 配置应用连接的凭据，运行发布检查。
3. 发布应用版本并显式绑定到客户渠道。
4. 在预览与调试中验证只读技能，写操作仍须人工确认。

页面持续显示“快速体验模式”。Demo 仅验证流程，不代表真实回答质量；不连接真实订单业务，不提供真实 OCR、向量检索或 GPU 推理。MinIO、Milvus、外部解析服务均不启动；原始文件仍存 PostgreSQL，非内存临时存储。体验模式默认单租户，不适合公开或多人生产使用。

```sh
# 状态与日志
 docker compose -f deploy/quickstart/compose.yaml ps
 docker compose -f deploy/quickstart/compose.yaml logs --tail=100 app
# 停止并保留数据
 docker compose -f deploy/quickstart/compose.yaml down
# 再次启动（已有镜像时无需重新构建）
 docker compose -f deploy/quickstart/compose.yaml up -d --wait
```

重置会删除所有体验数据，只在明确需要清空时手动执行 `docker compose -f deploy/quickstart/compose.yaml down -v`。修改入口端口可设置 `NEXUSDESK_PORT`。本地 PostgreSQL 密码仅限隔离的体验网络，不能复用于生产。

### 体验模式开启执行能力开关

执行相关开关默认全部 fail-closed（关闭），控制台的「执行与能力」区块只读展示 Engine 三元组。要让「预览能力」按钮与能力收窄入口出现，必须同时打开两个开关（只开 Phase 3 不开编排器时控制台会提示部署配置错误）：

```sh
AGENT_EXECUTION_ORCHESTRATOR_ENABLED=true AGENT_EXECUTION_PHASE3_ENABLED=true \
  docker compose -f deploy/quickstart/compose.yaml up -d postgres app
```

Phase 4 Runtime Host 与 Phase 5 Codex 是单独决策的高风险启用项，同样以变量提供、默认关闭：Runtime Host 需要 `AGENT_EXECUTION_RUNTIME_HOST_ENABLED=true` 加非空 `AGENT_EXECUTION_RUNTIME_HOST_ID`（如 `quickstart-runtime`）；Codex 引擎注册要求 `AGENT_CODEX_CLI_ENABLED=true`、`AGENT_CODEX_STAGE_A_VERIFIED=true`、`AGENT_CODEX_ALLOWED_VERSIONS='["0.169.0"]'` 与 `AGENT_CODEX_TRUSTED_TENANTS='["local"]'` 同时成立（版本与租户清单任一为空即保持禁用），且真实执行还要求镜像内装有 Codex CLI。本阶段控制台已提供 Codex Engine 选择与凭据引用输入，但凭据 lane（P6）仍需安全签字后才启用。

P4/G4 的可信目标还需要绝对路径 `AGENT_CODEX_CLI_EXECUTABLE_PATH`（容器内路径，如 `/opt/nexusdesk/codex/bin/codex`）；未设置时注册表为空，任何 Codex Run 在 spawn 前被拒绝。P6/G5 的凭据 lane 另需
`AGENT_EXECUTION_CREDENTIAL_KEY_FILE` 指向真实存在的安装密钥（缺失时 Broker 无法解密，Run 以 `engine_unavailable` 结束）。

Codex CLI 是 Node 进程，V8 启动时要预留大段虚拟地址空间：沿用通用 512 MiB 的 `AGENT_EXECUTION_RESOURCE_MEMORY_BYTES` 会让它在第一轮之前被 `SIGTRAP` 杀掉（实测 512 MiB 失败、1 GiB 成功）。因此启用 Codex 时必须把它抬到 **≥ 1073741824**（推荐 2147483648）：

```sh
AGENT_EXECUTION_RESOURCE_MEMORY_BYTES=2147483648
```

低于该下限时应用会在启动配置校验阶段直接拒绝，而不是让每个 Run 都以 `engine_unavailable` 结束。P5/G6 的演示挂载只暴露两个显式目录，默认值是空目录 `deploy/quickstart/codex-empty`，不会挂载宿主 home：

```sh
NEXUSDESK_CODEX_BIN_DIR=/home/nexus/.npm-global/bin \
NEXUSDESK_CODEX_NODE_DIR=/home/nexus/.nvm/versions/node/v22.23.5 \
AGENT_CODEX_CLI_EXECUTABLE_PATH=/opt/nexusdesk/codex/bin/codex \
AGENT_CODEX_PATH_ENV=/opt/nexusdesk/codex/node/bin:/opt/nexusdesk/codex/bin:/usr/local/bin:/usr/bin:/bin \
  docker compose -f deploy/quickstart/compose.yaml up -d postgres app
```

`AGENT_CODEX_MODEL`、`AGENT_CODEX_MODEL_PROVIDER`、`AGENT_CODEX_MODEL_BASE_URL` 与 `AGENT_CODEX_CREDENTIAL_ENV_KEY` 只描述无密钥 provider 元数据；平台会在每次执行的私有 `CODEX_HOME` 中生成 `config.toml`，`env_key` 只是变量名。禁止挂载 `~/.codex`、`auth.json`、`~/.codex/.env` 或整个 `/home/nexus`，也不要把真实密钥写进 `.env` 或 compose。要让配置在 CD 重新部署后仍然生效，把上述变量写入 `deploy/quickstart/.env`（compose 每次都会从该目录自动读取）。

### 模型渠道的出站主机白名单

模型网关只允许连接 `AGENT_MODEL_GATEWAY_ALLOWED_HOSTS` 中列出的主机（JSON 数组，默认包含 OpenAI、Anthropic、Gemini、DeepSeek、百炼、豆包、Moonshot、智谱、混元、小米等预设渠道地址）。新增自定义 OpenAI 兼容渠道时，如果服务地址的主机不在列表中，保存会返回 `model_address_not_allowed`。

- 体验模式：在 `deploy/quickstart/.env` 写入 `AGENT_MODEL_GATEWAY_ALLOWED_HOSTS=["www.duckcoding.ai"]`，然后 `docker compose -f deploy/quickstart/compose.yaml up -d app`。`["*"]` 会关闭主机名检查，仅建议临时排障使用。
- 生产：在 `deploy/production/.env` 设置同一个变量后重启 `api`。
- 界面维护：默认关闭。部署方设置 `AGENT_MODEL_GATEWAY_UI_ALLOWED_HOSTS=true` 后，管理员可在「模型网关 → 出站主机」添加公网 HTTPS 域名；应用白名单是追加的，环境变量白名单仍始终生效。
- 值必须是 JSON 数组。白名单只校验主机名（如 `www.duckcoding.ai`），是否带 `/v1` 由供应商的兼容接口约定决定。

## 生产部署：复用外部中间件

```sh
cp deploy/production/.env.example deploy/production/.env
# 编辑 .env，替换数据库、角色 Token 等占位符，模型可在启动后通过界面配置
sh scripts/deploy-production.sh --ref v0.3.0
# 或从注册表拉取已发布镜像，不在服务器上构建（.env 里设置 NEXUSDESK_IMAGE_REGISTRY）
# sh scripts/deploy-production.sh --ref v0.3.0 --pull
```

Linux 上一条命令完成“拉取指定发布版本 + 校验 + 构建 + 迁移 + 起栈”：`--ref` 会先 `git fetch origin --tags --prune` 再检出该 tag/分支（要求工作区干净，生产不要跟 `integration`）；不带 `--ref` 时按当前检出的代码部署。其他选项：`--pull` 拉取镜像而不构建（需在 `.env` 设置 `NEXUSDESK_IMAGE_REGISTRY` 与 `NEXUSDESK_VERSION`）、`--no-build` 复用本机已有镜像、`--check` 只校验配置不部署。

脚本在构建前校验 `.env` 存在、没有残留的 `REPLACE_*` 占位符、compose 配置有效；随后停止**全部**服务（含此前漏停的 channel-worker、memory-worker）、只执行一次 migrate、再以健康检查为准启动应用服务；migrate 或健康检查失败时打印恢复与回滚提示并返回非零。`sh nexusdesk deploy` 现在是它的简写。

PowerShell 使用 `Copy-Item` 复制模板，再执行 `.\nexusdesk.ps1 deploy`（同样的占位符与配置校验、全量停机、单次 migrate）。环境变量文件中的特殊字符按 Compose .env 规则引用；数据库 URL 的密码需要 URL 编码。不要把真实 .env、主密钥提交到代码仓库。

包含 Web、API、Runtime Worker、Channel Worker、Knowledge Worker、Memory Worker 六个常驻容器，共用后端镜像；另有一次性 migrate 服务。Memory Worker 执行会话摘要等异步记忆任务（复用 `memory_tasks` 表认领，非新中间件），与 Runtime Worker 解耦、可独立伸缩。中间件由外部提供，不重复启动、不修改已有 PostgreSQL / Milvus / MinIO。脚本先构建镜像，停止应用服务，重新执行迁移与已配置存储连接检查，成功后启动全部服务；迁移失败不启动应用。服务应用示例由 `AGENT_SERVICE_APP_EXAMPLES_ENABLED` 独立控制；如需在目标库预置行业案例，另设 `AGENT_SEED_INDUSTRIES=true`（写入 36 篇标注为虚构的演示文档，脚本不提供清理）。

migrate 一次性服务本身就是初始化步骤：建表（Alembic 迁移到 head）、创建默认管理员（admin / nexusdesk，首次登录强制改密）、创建主密钥、检查已配置的 Milvus / S3 连通性。`AGENT_SERVICE_APP_EXAMPLES_ENABLED=true` 时，会在库中已存在已发布 Agent 的前提下安装游戏玩家、购物消费、创作者与出行服务四个不可变服务应用示例；没有已发布 Agent 时该 seed 幂等返回 0，不伪造 Agent。也可在发布 Agent 后手动补跑：

```sh
docker compose --env-file deploy/production/.env -f deploy/production/compose.yaml run --rm --no-deps migrate python -m agent_platform.applications.seed_service_apps
```

该命令幂等：已存在的示例不会更新，用户复制后的应用也不会被覆盖，只补齐缺失的示例。示例数据是虚构演示内容；对话要真正回答，仍需先在界面发布 Chat 模型方案。示例装载失败只会打印告警并以退出码 0 结束 migrate（控制台照常启动，只是示例列表为空），按上面命令重跑即可，不会拖垮部署。

- PostgreSQL 必需；配置 `AGENT_DATABASE_URL`。
- 默认使用 `AGENT_MODEL_BACKEND=unconfigured`，无需模型密钥即可启动。界面提示添加供应商连接、Chat 模型和发布配置方案，再绑定到 Agent；未配置时对话明确返回配置提示，不降级 Demo。可选的旧版默认模型通过 `openai` 后端配置。
- 向量检索配置 Milvus 地址和凭据；仅关键词场景可以删除模板中的 Milvus 配置。
- 对象存储配置 S3 Endpoint、已有 Bucket、Access Key、Secret Key。迁移流程执行只读 `head_bucket` 检查，不自动创建或清空存储桶。不使用对象归档时删除整组 S3 配置。
- 扫描件 / 特殊格式解析服务通过 `AGENT_KNOWLEDGE_PARSER_URL` 按需配置。
- 生产拓扑只提供明文 HTTP，不生成也不挂载任何证书：Web 默认绑定 `127.0.0.1:8080`，由宿主机或已有入口代理（Nginx、Caddy、云负载均衡等）终止 TLS，容器本身不参与证书管理。确认网络访问控制后再设置 `NEXUSDESK_BIND`。这一条与体验模式不同——体验模式为方便局域网访问自带自签证书，生产请始终用受信任的证书对外服务。
- 生产不自动注入身份。全新部署使用 admin / nexusdesk 登录并首次改密；已有管理员不会被覆盖。服务令牌可通过登录页折叠入口使用，角色 Token 必须不同。企业 SSO 在开放平台配置。
- 模型、业务 API 域名必须列入相应白名单。API 与 Worker 读取相同的 .env，`AGENT_EMBEDDED_WORKER=false`。
- 运行时护栏（compose 已内置，可覆盖不删除）：每个容器都做日志轮转（json-file，10 MB × 3 个文件，`NEXUSDESK_LOG_MAX_SIZE` / `NEXUSDESK_LOG_MAX_FILES`），有内存、CPU、进程数上限（`NEXUSDESK_API_MEM_LIMIT`、`NEXUSDESK_WORKER_MEM_LIMIT`、`NEXUSDESK_RUNTIME_WORKER_MEM_LIMIT` 等，见 `.env.example`）。这些是防爆护栏，不是容量规划依据：扩容前请按上面的连接预算重新核算后覆盖。
- `init: true` 让 tini 充当 PID 1，迁移与 seed 派生的子进程会被回收，SIGTERM 也能在 `stop_grace_period` 内送达；后端容器 `cap_drop: ALL`（本来就以 uid 10001 的非 root 用户运行，无需任何 capability），全部容器带 `no-new-privileges`。Web 容器保留默认 capability（nginx master 需要切到 nginx 用户）。
- Web 容器健康检查打 nginx 自己的 `/healthz`，不依赖 API 就绪；`docker compose up -d --wait` 因此会等 Web 真正可服务。nginx 通过 Docker 内置 DNS（`127.0.0.11`，`valid=10s`）逐请求解析 `api`，API 容器重建后不会继续把流量打到旧地址。

### 单机内置中间件（--bundled）

默认生产拓扑复用外部中间件。需要在一台机器上连中间件一起起来时，用 bundled overlay：它在基础 compose 之上追加 PostgreSQL 17（pgvector）、Milvus standalone（内嵌 etcd、本地存储）与 MinIO，并把连接串以服务名注入所有后端容器。默认拓扑完全不受影响，连接串也不写回 `.env`。

```sh
# .env 里补上 POSTGRES_PASSWORD / MINIO_ROOT_USER / MINIO_ROOT_PASSWORD
sh scripts/deploy-production.sh --bundled --ref v0.3.0
# 或使用已发布镜像，不在服务器构建
sh scripts/deploy-production.sh --bundled --ref v0.3.0 --pull
```

Windows 对应 `.\nexusdesk.ps1 deploy -Bundled`。

要求与行为：

- `.env` 必须设置 `POSTGRES_PASSWORD`、`MINIO_ROOT_USER`、`MINIO_ROOT_PASSWORD`；外置那组 `AGENT_DATABASE_URL` / Milvus / S3 配置可以保留不动，bundled 模式会覆盖它们，占位符检查也会跳过这几项。
- 密码请用 URL 安全字符：`POSTGRES_PASSWORD` 会拼进 `AGENT_DATABASE_URL`，`MINIO_ROOT_PASSWORD` 会拼进 `mc` 的连接 URL；含特殊字符时必须百分号编码。
- 数据落在三个具名卷（项目名前缀）：`postgres_data`、`milvus_data`、`minio_data`。备份用 `docker compose ... exec postgres pg_dump ...` 与卷归档，`master.key` 仍然单独备份。
- 中间件不发布宿主机端口，只在 compose 网络内可达；首次部署会拉取 pgvector / Milvus / MinIO 镜像，内网可用 `POSTGRES_IMAGE`、`MILVUS_IMAGE`、`MINIO_IMAGE` 换源。
- 顺序由脚本保证：先等中间件健康并创建知识库桶，再停应用容器、跑一次 migrate、最后起应用。手动 `docker compose ... up -d` 时，overlay 给 migrate 加的 `depends_on` 条件保证同样的顺序。
- **它不是高可用或备份方案**：每个数据存储只有一份，主机故障即整体不可用；容量、备份与恢复要自己评估。正式生产仍建议外置中间件。

### 主密钥与已有数据

凭据卷保存 `/data/credentials/master.key`，三个后端容器共享。全新空数据库允许创建密钥；已有 gateway/tool 加密凭据却缺失密钥时迁移初始化会失败，禁止生成替代密钥后继续。

复用当前数据库前，先将原来的 `backend/data/credentials/master.key` 放入生产凭据卷（不可重新生成）：

```sh
# 使用相同 Compose 项目名。目标卷由一次性服务创建。
docker compose --env-file deploy/production/.env -f deploy/production/compose.yaml build migrate
docker compose --env-file deploy/production/.env -f deploy/production/compose.yaml run --rm --no-deps --user root -v /absolute/path/to/master.key:/restore/master.key:ro migrate sh -c 'cp /restore/master.key /data/credentials/master.key && chown 10001:10001 /data/credentials/master.key && chmod 600 /data/credentials/master.key'
```

仅在新建/恢复卷时执行；不要覆盖正在使用的密钥。备份数据库时单独安全备份主密钥，以及外部 MinIO/Milvus 数据。更改租户 ID 不会迁移已有租户数据。

### 升级、扩容与排障

升级前备份数据库与密钥，再执行 `sh scripts/deploy-production.sh --ref <新版本 tag>`。该命令有应用停机窗口，当前不提供滚动升级或自动数据库回滚。旧镜像不能代替数据库备份。可使用 `NEXUSDESK_VERSION` 标记镜像版本；正式发布建议固定并验证基础镜像 digest。

```sh
docker compose --env-file deploy/production/.env -f deploy/production/compose.yaml ps
docker compose --env-file deploy/production/.env -f deploy/production/compose.yaml logs --tail=100 migrate api runtime-worker knowledge-worker memory-worker
# 扩容前核算每进程数据库连接池、模型限流及资源占用
docker compose --env-file deploy/production/.env -f deploy/production/compose.yaml up -d --scale runtime-worker=2 --scale knowledge-worker=2 --scale memory-worker=2
```

API 就绪检查为 `/api/v1/ready`；它不代表模型调用一定成功。Web 容器健康检查打 nginx 自己的 `/healthz`，与 API 解耦。Worker 暂无独立 HTTP 健康接口，需结合容器日志、租约与任务进度判断。Nginx 已关闭流式缓冲、代理读超时为 650 秒，并对 `/api/` 与 `/openapi/` 关闭 gzip（避免流式响应被压缩缓冲）；代理允许 100 MB，请求仍受后端上传限制约束。

PostgreSQL 的连接预算应覆盖 API 和每个 Worker 的独立连接池。Milvus 内部推理/索引所需资源另行评估；生产 Compose 是部署拓扑，不等于高可用、SSO、监控、备份恢复等生产验收全部完成。

## 演示业务接口（mock-business）

服务应用连接需要一个真实可访问的上游。仓库自带一个演示服务 `backend/examples/mock_business`，暴露 25 个业务接口（订单、工单、客户、账单等）与 15 个业务对象夹具，响应体统一为 `{code,message,data}`，并支持故障注入，用于验证超时、5xx 与降级路径。

**三套 Compose（根目录 `compose.yaml`、体验模式、生产拓扑）都包含该服务。** 根目录与体验模式默认启动；生产拓扑默认不启动（见下文），需要时用 `--profile demo` 显式拉起。不需要它时用显式服务名启动其余部分：

```sh
# 体验模式只要应用和数据库
docker compose -f deploy/quickstart/compose.yaml up -d postgres app
# 本地开发只要数据库
docker compose up -d postgres
```

体验模式直接 `up -d` 即可，服务在 Compose 网络内的地址是 `http://mock-business:8010`，宿主机调试用 `http://127.0.0.1:8010`（仅绑定回环，可用 `NEXUSDESK_MOCK_PORT` 改端口）。

生产拓扑把它放在 `demo` profile 之后，`sh nexusdesk deploy` 默认不启动它——一个不校验调用方、还能被注入 5xx 的上游不该默认跑在生产。需要演示验证时显式拉起：

```sh
docker compose --env-file deploy/production/.env -f deploy/production/compose.yaml \
  --profile demo up -d mock-business
```

它不发布宿主机端口，只允许同网络的 `api` 访问。`.env.example` 仍把 `mock-business` 放进 `AGENT_TOOL_ALLOWED_HOSTS` 并打开 `AGENT_TOOL_ALLOW_PRIVATE_NETWORKS`（该服务解析到私网 172.x 地址，两个都要），但只在启用该服务时才需要；接入真实业务系统后一并去掉这两项即可。

**启用即需清理**：这个服务不校验调用方，还能被外部触发注入 5xx，留在生产环境等于人为开了一个故障入口。演示结束后执行 `docker compose ... --profile demo stop mock-business`，并去掉 `.env` 里的 `mock-business` 白名单项与 `AGENT_TOOL_ALLOW_PRIVATE_NETWORKS`。部署脚本每次都会 `docker compose stop` 停掉全部服务（包括此前用 `--profile demo` 起的 mock-business），随后只重启六个常驻服务，因此它不会在下次部署中自行复活。

镜像：

```sh
# 已有本地构建（三套 Compose 的默认值）
docker build -t nexusdesk/mock-business-api:local backend/examples/mock_business
# 内网无法直连 Docker Hub 时换基础镜像源
docker build --build-arg PYTHON_IMAGE=<mirror>/library/python:3.12-slim-bookworm \
  -t nexusdesk/mock-business-api:local backend/examples/mock_business
```

生产环境建议推送到私有仓库，再用 `NEXUSDESK_MOCK_IMAGE` 指向带 tag 的镜像，不要依赖服务器上的源码目录。

**关键：服务地址写在数据里，不写在环境变量里。** 应用连接的目标地址由界面配置（服务应用 → 应用连接 → 服务地址），因此换拓扑后要同步改地址：

| 平台跑在哪 | 应用连接里填 |
|---|---|
| 宿主机（本地开发，`compose.yaml`） | `http://127.0.0.1:8010` |
| quickstart 的 `app` 容器 | `http://mock-business:8010` |
| production 的 `api` 容器 | `http://mock-business:8010` |

地址填错的表现是连接保存成功、发布检查或调试执行时报连接失败 / 404，不会在保存阶段伪造成功。演示接口的路径清单位于 `backend/examples/mock_business/README.md`；在应用连接中按技能参数映射配置对应路径与结果字段。

## 记忆检索：pgvector 与降级模式

事件记忆（工单事件、待办承诺）的语义检索依赖 PostgreSQL 的 pgvector 扩展。quickstart 的默认 PostgreSQL 镜像为 `pgvector/pgvector:pg17`（pgvector 官方只提供 Debian 变体，没有 alpine tag）；`POSTGRES_IMAGE` 是镜像源覆盖口。注意：**升级与回退都不是"只换镜像"**——升级需按下文"手工启用 vector（存量库）"执行幂等步骤，回退必须先按"回退到普通镜像"执行清理 DDL，否则 `memory_items` 全表不可用。

注意：**在存量数据卷上把镜像从 `postgres:17-alpine` 换成 `pgvector/pgvector:pg17` 并不会自动启用 vector 模式**。vector 列由迁移 0036 的探测块在建库迁移当时一次性创建，换镜像不会重跑迁移；此时扩展未装、列不存在，启动探测保持 text 模式。换镜像后需按下文"手工启用 vector（存量库）"执行一次幂等步骤。全新部署（空数据卷）无此问题，迁移会自动装好扩展与列。

两种检索模式的行为差异：

| | vector 模式（有 pgvector） | text 模式（无 pgvector 或未配置向量模型） |
| --- | --- | --- |
| 触发条件 | 扩展可用，且配置 `AGENT_MEMORY_EMBEDDING_PROFILE_ID` / `AGENT_MEMORY_EMBEDDING_PROFILE_VERSION` 指向已发布的 Embedding 配置方案（输出维度须为 1536） | 任一条件不满足即降级，启动日志给出 warning |
| 检索方式 | 向量余弦相关度 × 时间衰减 | 关键词（TSVECTOR，中文以 ILIKE 兜底）× 同一时间衰减 |
| 结果质量 | 语义相近即可命中 | 依赖词汇重叠，中文召回质量较低 |
| embedding 失败 | 条目标记 `embedding_failed`，每日维护任务限量重试；重试成功前该条目不参与召回 | 不适用 |

功能开关与检索模式无关：`memory_search` 工具、待跟进事项注入、事件 TTL（`AGENT_MEMORY_EVENT_TTL_DAYS`，默认 180 天）在两种模式下行为一致；`AGENT_MEMORY_VECTOR_ENABLED=false` 可在有 pgvector 的环境强制 text 模式（对比测试用），`AGENT_MEMORY_EVENT_ENABLED=false` 只停止新事件写入。

**手工启用 vector（存量库）**：以下场景都需要这一组幂等步骤——quickstart 存量数据卷换 pgvector 镜像后、以及生产环境在外部 PostgreSQL 上启用 vector。在目标库执行（quickstart 可用 `docker compose exec postgres psql -U nexusdesk -d nexusdesk`；`CREATE EXTENSION` 需 superuser）：

```sql
CREATE EXTENSION IF NOT EXISTS vector;
ALTER TABLE memory_items ADD COLUMN IF NOT EXISTS embedding vector(1536);
CREATE INDEX IF NOT EXISTS memory_items_embedding
    ON memory_items USING hnsw (embedding vector_cosine_ops);
```

然后配置 `AGENT_MEMORY_EMBEDDING_PROFILE_ID` / `AGENT_MEMORY_EMBEDDING_PROFILE_VERSION` 指向已发布的 Embedding 配置方案（输出维度 1536）并重启服务；启动探测即切换 vector 模式，新写入的事件条目开始生成 embedding。步骤可重复执行（全部幂等）。只执行一半（例如装了扩展但没建列）时探测保持 text 模式并输出 warning 日志，不会运行期报错。启用前已存在的存量条目没有 embedding，不参与召回（vector 检索含 `embedding IS NOT NULL` 硬条件，关键词兜底只在查询 embedding 失败时整查询降级），直到被覆写补上 embedding。

**回退到普通镜像（清理 DDL 是强制前置）**：从 pgvector 镜像回退 `postgres:17-alpine` 时，**必须先在 pgvector 镜像上**执行清理 DDL，再切换镜像：

```sql
ALTER TABLE memory_items DROP COLUMN embedding;
DROP EXTENSION vector;
```

HNSW 索引随列级联删除，无需单独处理。清理完成后设 `POSTGRES_IMAGE=postgres:17-alpine` 重建容器，启动探测自动降级 text 模式，事件数据保留。**切勿跳过清理直接换镜像**：普通镜像没有 vector 二进制，`memory_items` 挂着 vector 类型列会导致任何查询在规划期报 `could not access file "$libdir/vector"`——全表不可读写，且在 alpine 上 `DROP COLUMN` / `DROP INDEX` 同样报该错，没有 SQL 级自救手段，只能换镜像回 pgvector 再清理。回退会丢弃全部 embedding；之后若重新启用 vector，重走"手工启用 vector（存量库）"即可，新写入/覆写的条目会重新生成 embedding。

**就地切换镜像的数据卷注意事项（升级、回退两个方向都适用）**：同一数据卷在 alpine（musl）与 Debian（glibc）镜像之间切换时，glibc 的 locale/collation 提供方与 musl 不同，文本索引可能报 collation version mismatch（实测 alpine→Debian 与 Debian→alpine 双向切换均会出现该 warning）。切换后应对该库执行一次 `REINDEX DATABASE`（例如 `docker compose exec postgres psql -U nexusdesk -d nexusdesk -c 'REINDEX DATABASE nexusdesk'`）；全新部署无此问题。

生产环境的 PostgreSQL 是外部中间件（生产 Compose 不含 postgres 服务，零变更）：按上文"手工启用 vector（存量库）"在目标库执行幂等步骤并配置 Embedding profile 后，重启即切换 vector 模式；不执行则保持 text 模式，功能完整可用。生产如需停用 vector，同样必须先 `DROP COLUMN embedding` 再 `DROP EXTENSION vector`（顺序不可反），否则表同样不可用。pgvector 数据随普通 PG dump 备份，备份/升级流程不变。生产 memory-worker 的部署形态不变，仅通过代码获得 event_write / TTL / 重试任务处理能力。

## 自动部署（GitHub Actions CI/CD）

`.github/workflows/deploy.yml` 在 main 分支 CI 通过后（或手动触发）自动部署 quickstart 单容器拓扑：Actions 构建 `quickstart` 镜像推送到 GHCR（`ghcr.io/<owner>/nexusdesk-quickstart:<12 位 sha>`），再 SSH 登录服务器执行 `docker compose pull && up -d --wait`。容器引导自动执行数据库迁移，健康检查未通过则部署失败。只修改文档、CI 或测试时不会构建和部署新镜像；手工触发始终执行完整部署。

同一次构建还会把生产用的 `nexusdesk-backend` 与 `nexusdesk-web` 镜像按同一个 SHA 标签推到注册表，但这套工作流**不会部署生产**——生产部署仍由人工执行（见上文“镜像与网络”）。

配置 Docker Hub 凭据后，部署前会先用 `buildx imagetools create` 把同一镜像直传到 Docker Hub（`docker.io/<namespace>/nexusdesk-quickstart`），并优先从 Docker Hub 拉取；这样可避开部分服务器访问 GHCR 过慢的问题。同步或登录失败会直接回退 GHCR；Docker Hub 拉取超时也会在服务器上自动切换到使用临时 `GITHUB_TOKEN` 鉴权的 GHCR。若命名空间与登录账号不同（例如目标是组织），另外设仓库变量 `DOCKERHUB_NAMESPACE`，官方仓库默认使用 `groundedcore`，其他仓库默认取 `DOCKERHUB_USERNAME`。


自动部署会顺带把访问地址交给证书：`NEXUSDESK_TLS_HOSTS` 默认取 `DEPLOY_HOST`，也就是服务器实际被访问的那个地址；两者不一致时，用仓库变量 `NEXUSDESK_TLS_HOSTS` 覆盖（多个地址用英文逗号分隔）。少了这一步，证书只覆盖回环地址，用公网地址访问时浏览器会提示名称不匹配——注意这和"证书不受信任"是两条不同的警告，导入 `ca.crt` 只能消除后者。

自动部署默认把端口绑定到 `0.0.0.0`（`NEXUSDESK_BIND`）。这意味着体验入口会直接对公网开放，请先用安全组/防火墙把 8080 限制到可信 IP。

> **安全说明**：体验入口不再注入身份——未携带凭据的请求会被 API 以 401 拒绝，但登录口令 admin / nexusdesk 是公开写在仓库里的，因此这道防线只挡扫描器和误入者，不构成认证边界。服务器上建议保持默认的 `127.0.0.1` 绑定并只通过 SSH 隧道访问（`ssh -L 8080:127.0.0.1:8080 user@server`，本地用 `https://localhost:8080`）；确需对公网开放时，请在入口外加一层真正的认证（如 Nginx `auth_basic` 或 IP 白名单）。quickstart 使用演示模型（`AGENT_MODEL_BACKEND=demo`）、容器内嵌 PostgreSQL，定位是体验与小规模验证，不适合多人生产使用。

自动部署（`deploy.yml`）只拉起 `postgres` 与 `app`，**不会启动 `mock-business`**：公网体验站不该运行一个不校验调用方、还能被注入 5xx 的上游。模板里的 `up -d` 会带上它，CD 的命令行则是显式的 `up -d postgres app`。要在服务器上手动启用，执行 `docker compose -f deploy/quickstart/compose.yaml up -d mock-business`。

### 服务器一次性准备

```sh
# 1. 检出仓库（构建发生在 Actions，服务器只需 compose 文件）
git clone https://github.com/GroundedCoreAI/nexusdesk.git /home/nexus/nexusdesk

# 2. GHCR package 首次推送后默认为私有。官方 CD 会优先从已配置的 Docker
#    Hub 镜像拉取；同步失败时用当次 workflow 的临时 GITHUB_TOKEN 登录 GHCR。
#    仅当你在 Actions 之外手工部署且 GHCR package 仍为私有时，才需要 PAT：
docker login ghcr.io -u <github-username> -p <pat>

# 3. 为 Actions 生成专用部署密钥（不要复用个人密钥）
ssh-keygen -t ed25519 -f ~/.ssh/nexusdesk_deploy -N ""
cat ~/.ssh/nexusdesk_deploy.pub >> ~/.ssh/authorized_keys
```

postgres 镜像仍从 Docker Hub 拉取；服务器访问 Docker Hub 受限时，设置 `POSTGRES_IMAGE` 指向可达镜像源（见下文“镜像与网络”）。

### GitHub 仓库配置

在 Settings → Secrets and variables → Actions 添加仓库级 secrets：`DEPLOY_HOST`、`DEPLOY_PORT`、`DEPLOY_USER`、`DEPLOY_SSH_KEY`（上面生成的私钥全文）。Actions 推送 GHCR 使用内置 `GITHUB_TOKEN`，无需额外配置。如需人工审批后再部署，可在 Settings → Environments 创建环境并在 workflow 的 job 上加 `environment:` 引用（引用不存在的环境会自动创建），将 secrets 迁移到环境作用域。

推送到 Docker Hub 需要两项，缺任意一项时会跳过镜像同步并回退到 GHCR（不报错）：

| 名称 | 类型 | 值 |
| --- | --- | --- |
| `DOCKERHUB_USERNAME` | Variables | Docker Hub 用户名，**同时作为镜像命名空间** |
| `DOCKERHUB_TOKEN` | Secrets | Docker Hub 的 access token，权限需含 **Read & Write**（用登录密码无效） |

配置后，CD 会在部署前同步镜像并从 Docker Hub 拉取，避免部分服务器访问 GHCR 过慢；同步失败则自动回退 GHCR。`DOCKERHUB_USERNAME` 放在 Variables 而不是 Secrets：step 级 `if` 读不到 secrets 上下文，用户名不敏感，正好兼作开关。token 仍然只放 Secrets。要用命令行设置时，`gh secret set` 会交互式提示粘贴，凭据不进命令历史。


回滚到历史版本：在服务器上执行 `NEXUSDESK_VERSION=<旧commit-sha> NEXUSDESK_IMAGE_REGISTRY=ghcr.io/<owner>/ docker compose -f deploy/quickstart/compose.yaml up -d`（注意数据库迁移不支持自动回滚；数据保存在 `postgres_data` 与 `app_data` 卷中，回滚镜像不会丢失数据）。

## 镜像与网络

CD 工作流先将镜像发布到 GHCR，配置 Docker Hub 凭据后再同步。测试部署和生产镜像使用 12 位提交 SHA 固定版本；单容器体验同时发布 `<SHA>-standalone` 和默认拉取的 `latest`。

| 目标 | 镜像名 | 用途 |
| --- | --- | --- |
| `quickstart` | `nexusdesk-quickstart:<SHA>` | 测试服务器，由 Compose 启动依赖 |
| `demo-standalone` | `nexusdesk-quickstart:<SHA>-standalone` | 单容器体验，通过验证的 integration 构建同步更新 `latest` |
| `backend` | `nexusdesk-backend` | 生产拓扑的 API 与各 Worker |
| `web` | `nexusdesk-web` | 生产拓扑的 Nginx + 前端 |

注册表有两个：`ghcr.io/<owner>/<镜像名>`（首次发布默认私有；CI 使用临时 token 拉取，也可在 Packages 中手动设为公开）与 `docker.io/<namespace>/<镜像名>`（便于搜索和分享，但匿名拉取**有限速**，按 IP 计）。Docker Hub 凭据缺失或同步失败时 CD 自动回退 GHCR。生产服务器从 GHCR 拉私有包时需要 `docker login ghcr.io`（带 `read:packages` 的 PAT）；把包设为公开或改用 Docker Hub 镜像可免登录。

因此生产服务器可以不装源码、不跑构建，只保留 compose 文件与 `.env`：

```sh
# .env 里只需写好 NEXUSDESK_IMAGE_REGISTRY
sh scripts/deploy-production.sh --ref v0.3.0 --pull
```

`--ref` 检出发布 tag，并把本次运行的镜像 tag 固定为该提交 SHA 的前 12 位（通过导出 `NEXUSDESK_VERSION` 覆盖 .env 插值，不修改文件）；`--pull` 先 `docker compose pull`，再按健康检查起栈。没有仓库源码时（只拷了 compose 文件与 `.env`），直接在 `.env` 写死 `NEXUSDESK_VERSION=<12 位 sha>`，再执行 `docker compose ... pull && up -d --wait`。

回滚 = `sh scripts/deploy-production.sh --ref <上一个 tag> --pull`（前提是该 SHA 的镜像已由一次成功的 CI 构建发布过）。数据库迁移仍不支持自动回滚，恢复要用备份。本地构建路径不受影响——不设 `NEXUSDESK_IMAGE_REGISTRY` 时镜像名回到 `nexusdesk-backend:local` / `nexusdesk-web:local`。

镜像来源：`main` 上发布提交（release 合并提交）的 CI 成功后构建并发布版本镜像；`integration` 的 CI 成功时同样发布（供测试服务器与回滚验证）。生产部署本身仍需人工执行，工作流不会自动部署生产。

用预构建镜像启动 quickstart（跳过本地构建前端）：

```sh
NEXUSDESK_IMAGE_REGISTRY=docker.io/<namespace>/ NEXUSDESK_VERSION=<12 位 sha> \
  docker compose -f deploy/quickstart/compose.yaml up -d
```

注意 `NEXUSDESK_VERSION` **必须显式指定**：默认值是 `local`，那是本地构建用的标签，注册表上没有。

也**不必克隆仓库**：compose 文件是唯一需要的仓库文件，可以单独取用。`name` 固定了项目名、卷全是具名卷，所以与当前目录无关。

```sh
curl -fsSLo compose.yaml https://raw.githubusercontent.com/<owner>/nexusdesk/main/deploy/quickstart/compose.yaml
NEXUSDESK_IMAGE_REGISTRY=docker.io/<namespace>/ NEXUSDESK_VERSION=<12 位 sha> docker compose -f compose.yaml up -d
```

Compose Quickstart 使用不带后缀的提交 SHA 标签。生产使用 `nexusdesk-backend` 和 `nexusdesk-web` 的同一 SHA 标签，或使用正式部署包固定的 Digest。

**排查提示**：compose 未声明 `pull_policy`，按 [Compose 规范](https://docs.docker.com/reference/compose-file/build/)的规则**先尝试拉取，拉不到才回退构建**。所以拉取一旦失败（标签写错、网络不通、撞限速），它会转去构建，而 `build.context`（`../..`）在单独取用的 compose 文件旁并不存在，最终报的是**构建上下文找不到**——看着像 compose 文件坏了，实际是拉取阶段就失败了。先用 `docker compose pull` 单独确认拉取是否通过，再判断问题出在哪一段。

Dockerfile 的 `quickstart`、`backend`、`web` 为三个构建目标，前端由 Node 构建后交给 Nginx，不运行 Vite 开发服务器。Python 使用 `uv.lock`，前端使用 `package-lock.json`。`.dockerignore` 排除密钥、环境配置、数据库目录和本地依赖。

通过 `NODE_IMAGE`、`PYTHON_IMAGE`、`NGINX_IMAGE`、`POSTGRES_IMAGE` 覆盖基础镜像来源，例如 `docker.m.daocloud.io/library/python:3.12-slim-bookworm`。生产变量写入 .env；快速体验通过当前 shell 环境设置。镜像代理不代替 npm、PyPI 和 Debian 软件源，构建机仍需访问这些依赖源。若主机禁用了 Docker 默认 bridge，可设置 `NEXUSDESK_BUILD_NETWORK=host` 后构建；该配置只改变构建网络，不改变容器运行网络。

## 从体验升级

先停止体验应用并备份 PostgreSQL 数据及 app_data 卷中的主密钥，将数据库恢复到生产 PostgreSQL、密钥恢复到生产凭据卷，然后配置真实模型并启动生产栈。不要让两套应用同时使用迁移中的数据库。接入 Milvus 后可对已有文档生成向量并发布；对象存储归档的既有文件迁移需单独执行，配置 S3 不会自动搬迁历史文件。

默认管理员初始化 SQL：`backend/migrations/sql/0029_default_admin.sql`。迁移与容器引导自动执行，按部署租户幂等创建，不重置已有密码。
