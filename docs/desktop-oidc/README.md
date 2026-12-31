# NexusDesk 桌面工作站登录接入

适用于首个注册的桌面公共客户端。桌面端打开系统浏览器，复用管理端和 Workspace 的统一登录页。用户确认授权后，桌面端获得独立会话。服务端使用 OIDC 授权码流程和 PKCE S256，支持下表中的协议子集。没有动态注册、密码模式、隐式模式、静默授权或全局退出接口。

## 1. 本地先跑通

| 配置 | 值 |
|---|---|
| issuer | `http://127.0.0.1:5173/api/v1/oidc` |
| discovery | [读取本地发现文档](http://127.0.0.1:5173/api/v1/oidc/.well-known/openid-configuration) |
| client_id | `nexusdesk-desktop`，已注册，大小写敏感 |
| token_endpoint_auth_method | `none`，不发 client_secret 或 Basic 认证 |
| response_type / response_mode | `code` / `query` |
| 推荐 scope | `openid profile nexusdesk offline_access` |
| 回调 | `http://127.0.0.1:{动态端口}/callback`，按实际监听端口替换 |
| API 根地址 | `http://127.0.0.1:5173/api/v1` |

示例需在浏览器所在电脑运行。保持本地管理端及后端启动，全部使用 127.0.0.1，避免与 localhost 的 Cookie 混用。远程部署将地址替换为受信 HTTPS 域名。回调始终使用桌面电脑的本地回环地址。不要把 issuer 改成仅提供 API 的 8000 端口。

使用同目录的 [desktop_login.py](desktop_login.py) 验证集成。脚本需要 Python 3.11+，不读取桌面项目配置，不保存令牌，结束时自动撤销测试桌面会话。已有依赖时可以跳过安装。

```powershell
python -m pip install "httpx>=0.28,<1" "PyJWT[crypto]>=2.10,<3"
python desktop_login.py --issuer http://127.0.0.1:5173/api/v1/oidc
```

预期浏览器出现登录页或直接出现账号授权确认。批准后终端依次报告 ID Token、UserInfo、刷新、/me 和撤销验证结果。拒绝会终止本次测试。正常应用应将拒绝视为取消。

## 2. 客户端实现顺序

所有协议路径均相对 issuer。建议由原生进程统一负责监听回调、打开浏览器、令牌兑换及安全存储。仅向渲染层提供必要的账号状态。不要在内嵌 WebView 中收集平台密码，也不要复制 Web Cookie。

| 方法和路径 | 用途 |
|---|---|
| GET /.well-known/openid-configuration | 发现端点。核对 issuer 与预配置值完全一致 |
| GET /authorize | 由系统浏览器发起，引导统一登录及确认 |
| POST /token | 表单兑换授权码或刷新令牌 |
| GET /jwks | 获取 RSA 公钥，根据 kid 匹配 |
| GET /userinfo | 携带 access_token 查询 sub 和可选 name |
| POST /revoke | 表单撤销当前桌面会话及同组令牌 |

### 发起登录

1. 仅绑定 IPv4 127.0.0.1，端口传 0 让操作系统选择。开始监听后再打开浏览器。使用精确路径 /callback，不带尾斜线、查询、片段或用户信息。每次仅发起一笔登录，同浏览器新请求会替换之前的授权绑定。
2. 使用安全随机数分别生成 state、nonce 和 code_verifier。建议前两者各 32 字节、后者 48 字节，再各自做无填充 Base64URL 编码。state 与 nonce 都必填，各 8–512 个可见 ASCII 字符。verifier 为 43–128 个 RFC 7636 非保留字符。
3. 计算 `code_challenge = BASE64URL_NOPAD(SHA256(ASCII(code_verifier)))`。原始 verifier 在内存中保留到兑换结束。用 URL 构造器编码下列查询参数。

```text
response_type=code
client_id=nexusdesk-desktop
redirect_uri=http://127.0.0.1:{port}/callback
scope=openid profile nexusdesk offline_access
prompt=consent
state={随机值}
nonce={独立随机值}
code_challenge={S256计算结果}
code_challenge_method=S256
```

`openid` 和 `nexusdesk` 必填。后者按当前用户及工作空间的既有权限授权 API，可能包含写操作。`profile` 增加显示名。`offline_access` 需要明确同意，才会得到刷新令牌。仅需短会话时省略它。每次都要求用户确认。授权请求有效期 10 分钟。Web 内部的登录、改密、企业 SSO 和确认接口由浏览器完成，客户端无需调用。

### 回调与兑换

成功回调带 `code`、`state`、`iss`，取消带 `error=access_denied`、`state`、`iss`。验证回调主机、端口、路径、state、iss，拒绝重复和冲突字段。只接受一次有效回调，关闭监听。超时或取消时丢弃本次凭据。不要将回调 URL 写入日志。

在 60 秒内向 /token 发送 POST。所有 POST 协议请求均使用 `application/x-www-form-urlencoded`，按字段编码。以下各行表示表单字段。

```text
grant_type=authorization_code
client_id=nexusdesk-desktop
code={回调返回的code}
redirect_uri={本次请求完全相同的回调地址}
code_verifier={本次保存的原始verifier}
```

成功响应示意，以下占位符没有认证能力。

```json
{
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "openid profile nexusdesk offline_access",
  "access_token": "<opaque>",
  "refresh_token": "<opaque>",
  "id_token": "<signed JWT>"
}
```

### 验证登录和访问业务 API

- 用支持 OIDC 的库和受信 JWKS 验证 ID Token。固定 RS256，按 kid 选公钥，验证签名、iss、aud、iat、exp、nonce。ID Token 有效期 5 分钟，用于确认身份。以 (iss, sub) 识别账号。未知 kid 可重新获取 JWKS 一次，无法验证则停止登录。
- 访问令牌是不透明字符串。仅向预配置的平台 API 发送 `Authorization: Bearer {access_token}`。调用 /userinfo 时确认 sub 与 ID Token 一致。
- 先请求 `GET /api/v1/me`，从 eligible_workspaces 选择有权工作空间，后续按需带 `X-Workspace-ID: {workspace_id}` 并重新请求 /me 获取该范围的 permissions。不要把角色名或 ID Token 当作业务授权。具体业务接口仍由服务端鉴权。

### 刷新与退出

访问令牌通常有效 900 秒，以 expires_in 为准。可提前约 60 秒刷新。刷新令牌最长自首次兑换起 30 天，轮换不延长上限。由一个进程串行刷新，并发调用共享同一结果。POST /token 表单如下，省略 scope。

```text
grant_type=refresh_token
client_id=nexusdesk-desktop
refresh_token={最新刷新令牌}
```

响应包含新 access_token、新 refresh_token、token_type、scope、expires_in，不再签发 ID Token。旧访问令牌立即失效。用系统凭据库原子替换刷新令牌。**重放已用刷新令牌会撤销整组桌面会话。** 若网络中断且无法确定服务端是否完成刷新，重新发起登录，避免重试旧令牌。

退出时 POST /revoke，表单传 `client_id=nexusdesk-desktop` 与 `token={最新刷新令牌}`，无刷新令牌时传当前访问令牌。成功或令牌未知均返回 200。清除本机状态。离线退出只能保证本地清除，应明确提示远端撤销尚未确认。桌面退出不影响 Web，反向亦然。禁用用户、撤销相关会话、修改本地密码或企业身份源配置变化可能要求重新登录。

## 3. 错误处理

| 情况 | 处理 |
|---|---|
| 发现文档 404 或返回 HTML | 核对 issuer 路径、后端配置及 /api/ 代理 |
| 400 invalid_request | 核对表单编码、注册回调、必填参数、S256，去掉重复参数 |
| 400 invalid_client | 核对 client_id，禁用 client_secret 与 Basic 认证 |
| 400 invalid_grant | 授权码过期、重复使用、回调或 verifier 不匹配、刷新失效等。重新授权 |
| 400 unsupported_grant_type / invalid_scope | 仅使用上述两种 grant，刷新时不传 scope |
| 回调 access_denied | 用户拒绝。回到未登录状态，等待用户主动重试 |
| 401 | 有最新刷新令牌时串行刷新一次，失败则重新授权。业务写入仅在可安全重试时重发 |
| 403 | 检查工作空间、账号状态及权限，避免循环刷新 |
| 429 或 5xx | 退避，向用户提示稍后重试。避免重复提交可能已消费的凭据 |

## 4. 服务端配置和发布检查

当前本机实例已配置。其他环境先执行 `uv run alembic upgrade head`，确认迁移 0122_desktop_oidc 已应用。后端未同时配置下列两项时不要启用客户端。两项均空时不挂载协议路由，配置不完整或私钥无效时启动失败。

| 设置 | 要求 |
|---|---|
| AGENT_OIDC_ISSUER | 对外可访问的完整 issuer，固定以 /api/v1/oidc 结尾，无尾斜线。生产使用 HTTPS |
| AGENT_OIDC_SIGNING_KEY | 独立 RSA 私钥，至少 2048 位，推荐 3072 位，未加密 PKCS#8 PEM 再单行 Base64 编码。仅由服务端秘密管理系统注入 |

前端和 API 由同一站点提供。/login 应回落到管理端 SPA，/api/ 应原样代理。所有副本使用同一发行者、公钥对应的私钥和数据库。禁止向客户端分发私钥。当前仅公布一个签名公钥，更换前安排切换窗口并考虑现有 ID Token 生命周期。不要记录令牌、请求体、授权码和回调查询串。发布前复核 HTTPS、反向代理、限流、密钥保管、真实企业身份源和实际桌面应用。此版本面向固定的第一方客户端，未做 OpenID 互操作认证。

协议参考包括 [OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html)、[原生应用授权 RFC 8252](https://www.rfc-editor.org/rfc/rfc8252.html)、[PKCE RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html) 和 [OAuth 安全最佳实践 RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html)。
