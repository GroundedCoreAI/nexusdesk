# 统一 Web 登录测试报告

> 状态 本地测试完成 · 2026-12-31 · 依据 04 · 基线 790050c 加本地改动

## 范围与环境
Windows，Python 3.12，Docker PostgreSQL 17，Chromium，两个 Vite 开发端口和真实 API。另用 Playwright 在同一源提供两个 dist 静态目录，API 由本地服务处理。

## 执行总览和逐条记录
|编号|测试位置|环境与结果|
|---|---|---|
|P1-UT-01|backend/tests/test_web_session.py 的 test_cookie_binding|本地两种身份源通过。Cookie 单独、错配、跨站和嵌入会话不可用|
|P1-IT-01|frontend/tests/web-session.spec.ts|开发双端口通过。目录页回跳、新标签、已有登录页、刷新均验证|
|P1-IT-02|同上及 test_browser_login_and_revocation|管理端与 Workspace 分别退出后两端均要求认证，重放已撤销 Cookie 被拒绝|
|P1-CM-01|backend/tests/test_enterprise_identity.py、test_local_admin.py 和 frontend/tests/login.spec.ts|模拟企业 viewer 访问用户管理返回 403，改密和过期流程通过|

## 输出摘要
- pytest tests/test_web_session.py tests/test_local_admin.py tests/test_enterprise_identity.py 共 29 passed。17 个警告含 Alembic 配置弃用与 SQLAlchemy 连接清理提示。
- Playwright 管理端登录 9 passed，Workspace 46 passed，双端真实服务 1 passed。双端构建通过。四种语言 5405 项通过检查。
- Ruff check 和架构门禁通过。7 个变动 Python 文件格式通过，全库 src 另有 26 个未修改文件格式提示。
- 两份 Compose 配置解析通过，生产配置使用示例环境。未构建或部署整栈镜像。

## 缺陷与残留风险
D1 短屏按钮超出可视范围，收起次要品牌文案后回归通过。D2 重试时辅助名称受加载图标影响，增加显式名称后通过。
R1 未运行可选知识库授权全流程及全量 CI。真实 IdP 和生产 HTTPS 仍待环境验证。复跑双端测试时配置 E2E_WEB_USER、E2E_WEB_PASSWORD 和 E2E_WORKSPACE_URL，使用有两端访问权的独立测试账号。