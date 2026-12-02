# NexusDesk Docker 部署

需要 Docker（Linux 容器）。部署包和源码方式还需要 `docker compose`。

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

默认内置 PostgreSQL。打开 <http://localhost:8081>，用 `admin` 和 `deploy/production/.env` 中的 `AGENT_INITIAL_ADMIN_PASSWORD` 登录，首次登录按提示改密。对外访问请由 HTTPS 反向代理接入。

使用外部 PostgreSQL 时，在 `init` 之后、`deploy` 之前编辑同一个 `.env`，将 `NEXUSDESK_DATABASE_MODE` 改为 `external`，并将 `AGENT_DATABASE_URL` 改为实际连接串。

```sh
docker ps -a --filter "label=com.docker.compose.project=nexusdesk-production"
docker compose --env-file deploy/release.env --env-file deploy/production/.env -f deploy/production/compose.yaml logs --tail 100 migrate api web
```

升级前备份 PostgreSQL 和凭据卷，保留原配置与主密钥。数据库迁移失败时，恢复需使用升级前备份。

## 快速体验：无需模型密钥

从源码构建时，在仓库根目录运行：

```sh
sh nexusdesk quickstart
```

```powershell
.\nexusdesk.ps1 quickstart
```

打开 <https://localhost:8080>，用 `admin / nexusdesk` 登录。
