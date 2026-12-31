# 技术设计

> 状态 设计基线 · 2026-12-31 · 依据 02

## 改动与数据模型
backend/migrations/versions/0122_desktop_oidc.py 新增待授权请求、授权和刷新记录。backend/src/agent_platform/core_platform/platform_services/identity/oidc.py 提供固定客户端的 OIDC 子集。access.py 复用原会话校验。frontend/src/features/auth/AuthBoundary.tsx 识别桌面请求并显示确认页。
## 流程
授权请求与 HttpOnly 随机值绑定，Web 身份确认后仅签发短期授权码。数据库行锁保证一次兑换。以独立的原生会话复用用户、供应商版本和权限撤销。令牌只存摘要。RS256 通过 PyJWT 和 cryptography 签名，公开 JWKS。刷新轮换，旧令牌重放撤销整组。
## 配置、上线与回滚
AGENT_OIDC_ISSUER 与 AGENT_OIDC_SIGNING_KEY 配套启用。生产仅 HTTPS。关闭两个配置后端点和令牌停止工作，重新启用前清理遗留授权。降级 0121 前撤销桌面会话。测试参见 04。
