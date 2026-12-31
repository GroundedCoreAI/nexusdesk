# 桌面授权协议测试报告

> 状态 本地完成 · 2026-12-31 · 依据 04 · 基线 790050c 加工作区修改

## 环境和执行总览
Windows、Python 3.12、PostgreSQL 17、Vite 5173、FastAPI 8000、Playwright Chromium。实际浏览器测试通过脚本将示例程序的系统浏览器启动函数定向到隔离 Chromium，运行真实回环 HTTP 监听，未读取或运行桌面项目。

|编号|位置|环境、判据和结果|
|---|---|---|
|P2-UT-01|backend/tests/test_desktop_oidc.py::test_registration|通过。拒绝错误客户端、回调、响应模式、缺少 nonce/state 和 plain|
|P2-IT-01|docs/desktop-oidc/desktop_login.py、test_desktop_grants|通过。首次浏览器登录、复用已有身份、拒绝授权、跨来源决策、一次性请求|
|P2-IT-02|test_desktop_grants，示例 run|通过。本地及模拟企业身份可用。JWKS 验签、nonce、UserInfo、API 和身份匹配。错误 verifier、回调、重复兑换失败|
|P2-IT-03|test_desktop_grants 两种来源|通过。无离线权限时不签发刷新令牌，刷新后旧值失效，重放导致整组撤销。退出 Web 后已有桌面会话保持，撤销后 API 返回 401。企业 viewer 被用户管理接口拒绝|
|P2-CM-01|独立库 oidc_migration_check 与 test_registration|空库 upgrade head、降至 0121、再升至 0122 均成功。未配置时 Provider 关闭|

## 回归、缺陷与残留
后端 test_desktop_oidc、test_web_session、test_enterprise_identity、test_local_admin、test_platform_settings 共 46 passed，15 条 Alembic 路径配置弃用提示。管理端 login.spec.ts 9 passed，web-session.spec.ts 1 passed，构建、5412 项四语言检查、Ruff lint、变更文件格式、架构门禁通过。未执行全量 CI。

测试驱动首次未接收到打开浏览器事件，改用预先注册的事件队列后测试通过。正式桌面客户端、生产代理、真实企业 IdP 和第三方互操作认证未测。