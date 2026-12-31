# 技术设计

> 状态 设计基线 · 2026-12-31 · 依据 02 FR-1~3

## 改动总览与数据模型
复用 local_admin_sessions 和 enterprise_sessions，无迁移。backend/src/agent_platform/core_platform/platform_services/identity/web_session.py 绑定 HttpOnly Cookie 与内存中的会话校验值。access.py 在原授权流程前解析，Cookie 单独不能授权，显式其他凭据不回退。
## 核心流程
/auth/web/login 登录，/auth/web/session 返回非独立凭据的校验值，/me 校验身份。企业回调复用一次性状态，嵌入端不参与。原注销和改密接口撤销会话。
frontend/src/features/auth/AuthBoundary.tsx 承载 /login 和原哈希入口。frontend-workspace/src/features/auth/AuthGate.tsx 仅回跳固定应用。跨标签通知、聚焦与定时检查同步变更。
## 配置与测试方案
生产同源 HTTPS，开发同主机 5173/5174。按 04 测试。
## 上线与回滚
同时替换两个前端和后端。先本机再评审。回滚整组镜像，旧客户端仍可用旧接口，必要时撤销浏览器会话。
