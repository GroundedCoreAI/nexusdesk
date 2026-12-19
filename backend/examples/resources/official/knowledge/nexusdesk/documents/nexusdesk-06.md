# 连接器参考指南

> 状态：样板 · 待业务负责人审核 · 非生产制度文件｜版本锚点：`00dbd514d597`（refactor/init-data-seeding）｜核对日期：2026-12-15｜生效日期：审核通过后由维护人填写

## 适用范围
NexusDesk 有三类对外连接：工具网关把业务 API 注册为模型可调用工具；客服渠道把企业微信、飞书、钉钉、Slack、Telegram、Discord 等消息平台接入会话；开放平台用应用密钥把 Agent 能力暴露给自研系统。三者凭据与身份体系不同，不要混用。

## 前置条件
工具只能使用 `AGENT_TOOL_ALLOWED_HOSTS` 中的固定主机；每次调用前重新解析并校验地址，拒绝回环、私网、链路本地、组播和保留地址。默认禁止私网地址，只有明确列入白名单的内部开发服务才可设置 `AGENT_TOOL_ALLOW_PRIVATE_NETWORKS=true`。参数 Schema 必须是 `type=object`、`additionalProperties=false`；GET 用标量查询参数，POST 将参数整体作为 JSON 请求体，暂不支持 multipart。

## 操作步骤
1. 注册工具：在工具目录填写固定 URL、方法、参数 Schema 与鉴权。密钥可直接填写（保存在 `tool_credentials` 并加密）或用 `headers_from_env` 引用 `AGENT_TOOL_SECRET_` 前缀变量；修改 URL 或请求头名称后须重新输入密钥。
2. 控制版本：保存草稿不改变发布版本；修改后发布工具版本并重新发布 Agent。旧版本继续使用旧密钥；紧急阻断可停用工具或在上游撤销密钥。停用不撤回已经发出的 HTTP 请求。
3. 接入渠道：通用渠道用一次性明文 token（数据库只存摘要）和 `X-Channel-Token`，相同 message_id 与内容返回已处理结果，同 ID 不同内容返回 409；原生渠道通过 webhook 验签/解密后写入入站 outbox 并立即 ACK，由 Worker 建立会话。
4. 开放平台调用：管理员创建应用并授权已发布 Agent，服务端用 `opk_` 密钥调用 `/openapi/v1`，携带 `X-External-User-ID` 和 `Idempotency-Key`；密钥不得放在网页或移动端。
5. 运维核对：渠道投递记录与失败重试通过 `/channels/{id}/deliveries` 查看；开放平台请求日志含 request_id/run_id，不保存密钥与正文。

## 验证方法
核对工具调用事件与运行记录中的工具名、参数校验结果和错误码；用渠道投递列表检查失败重试，用开放平台请求日志的 X-Request-ID、request_id/run_id 串联调用链。凭据本身不回显、不入日志，验证时只能检查引用与状态。

## 限制与风险
本样板取自仓库文档，只描述该提交可确认的行为；历史文档中的旧口令、已移除的启动演示数据和目标态规划不能当作当前事实。实际界面、字段与权限以部署版本和运行环境为准；高风险操作应保留人工确认与审计。HTTP 方法不能证明接口无副作用：GET 工具只应注册真正只读的接口。POST 写入需要按业务补授权确认、幂等与结果核查；外部 CRM/订单/退款写入仍需专用适配器。MCP 适配仍在规划，通用渠道 token 不应发给终端客户。

## 依据与生效

- `docs/guides/platform.md#权限及工具配置`
- `docs/guides/platform.md#接口分组`
- `docs/architecture/runtime.md`
- `docs/guides/open-platform.md`

- 生效：审核通过后由维护人填写；当前状态为样板 · 待业务负责人审核 · 非生产制度文件。
