# 快速入门参考指南

> 状态：样板 · 待业务负责人审核 · 非生产制度文件｜版本锚点：`00dbd514d597`（refactor/init-data-seeding）｜核对日期：2026-12-15｜生效日期：审核通过后由维护人填写

## 适用范围
用于首次启动 NexusDesk 并确认基础能力可用。三种入口分别是独立 Demo（单容器内置 PostgreSQL）、Quickstart Compose（应用容器 + 独立 PostgreSQL）和生产部署包（web/workspace/api/worker 分离）。选择前先确认目标环境是本地体验还是生产，不要把体验模式的结论当作生产验收。

## 前置条件
Docker 20.10+、Docker Compose v2 与 Linux 容器模式是文档给出的基线；首次启动需要联网拉取镜像或构建前端。生产部署需要 HTTPS 反向代理、持久化数据库与环境变量文件；初始管理员口令来自 `AGENT_INITIAL_ADMIN_PASSWORD`，首次登录必须改密。历史 quickstart 文档里的 `admin/nexusdesk` 属于旧体验镜像，当前分支不再通用。

## 操作步骤
1. 本地体验执行 `sh nexusdesk quickstart`（Windows PowerShell 用 `.\nexusdesk.ps1 quickstart`），或使用发布镜像并绑定 `127.0.0.1:8080`；需要可复现版本时选择对应提交的 SHA 标签，不要长期使用 `latest`。
2. 打开 `https://localhost:8080`；自签证书告警是体验模式的预期现象。生产环境必须由边缘代理终止证书。
3. 用部署环境配置的初始管理员账号登录并立即改密，再打开 `https://localhost:8080/workspace/` 确认工作台可用。
4. 核对基础初始化结果：数据库迁移已执行到 head、默认管理员已创建、凭据主密钥已生成；生产 `migrate` 还应检查已配置存储。这些信息来自部署初始化，不代表业务示例已安装。
5. 按资源加载流程按需安装官方资源；新的资源加载器仍在建设中，不应假设启动后自动出现业务案例。

## 验证方法
端口冲突时先停占用进程或调整 compose 端口映射；页面长时间转圈时用 `docker compose -f deploy/quickstart/compose.yaml logs -f app` 或 `docker logs -f nexusdesk-demo` 查看日志。用 `/api/v1/me`、`/api/v1/policy` 确认当前角色与运行策略；数据库版本用 Alembic 查询确认。

## 限制与风险
本样板取自仓库文档，只描述该提交可确认的行为；历史文档中的旧口令、已移除的启动演示数据和目标态规划不能当作当前事实。实际界面、字段与权限以部署版本和运行环境为准；高风险操作应保留人工确认与审计。体验模式使用模拟模型、不连接真实业务系统；数据库迁移不支持回滚，升级前须备份。部署初始化不会写入业务示例，代码清除也不会删除数据库中已有的旧演示数据；需要干净环境应重置数据库。

## 依据与生效

- `docs/getting-started/quickstart.md`
- `deploy/README.md#基础初始化与演示数据`
- `deploy/README.md#选择部署方式`
- `README.md#Current status and limits`
- `CHANGELOG.md#v0.3.0`

- 生效：审核通过后由维护人填写；当前状态为样板 · 待业务负责人审核 · 非生产制度文件。
