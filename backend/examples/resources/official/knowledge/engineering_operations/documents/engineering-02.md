# REST API 参考指南

> 状态：样板 · 待业务负责人审核 · 非生产制度文件｜来源类型：官方标准 / 上游项目官方文档｜核对日期：2026-12-15｜适用版本：RFC/ISO/官方项目文档 2026-12 核对版｜生效日期：审核通过后由维护人填写

## 适用范围

用于设计、评审与排障基于 HTTP 的业务接口，重点是方法语义、状态码、幂等性与版本化。REST 是一种架构风格而非强制标准；本指南以 RFC 9110 的方法语义为准绳，适用于对外 API 与内部服务接口。

## 前置条件

明确资源的名词模型（URI 表示资源，而非动作）、认证授权方式、幂等键策略与错误码约定；接口双方需对‘安全方法’与‘幂等方法’的定义一致，否则重试策略会出错。

## 操作步骤

1. 用名词命名资源：集合用复数（/orders），单项用标识（/orders/{id}）；动作语义优先通过 POST 子资源表达，而非把动词塞进 URI。
2. 按语义选方法：GET 用于读取（安全且幂等），PUT 用于整体替换（幂等），PATCH 用于局部修改，POST 用于创建或触发处理（既不承诺安全也不承诺幂等），DELETE 用于删除（幂等）；依据见 RFC 9110 第 9 节与 IANA 注册表。
3. 正确使用状态码：200/201/204 表达成功，400 表达客户端错误，401 未认证，403 已认证但无权限，404 不存在，409 冲突，429 限流，5xx 服务端错误；错误响应体采纳 RFC 9457 的 problem+json 结构。
4. 约定幂等与重试：对 POST 写操作引入 Idempotency-Key，服务端按键去重；客户端只对幂等方法或带幂等键的请求自动重试。
5. 用 OpenAPI 3.1 固化契约并纳入版本管理与契约测试，字段增删改遵循兼容策略。

## 验证方法

用 IANA 注册表逐一核对所用法方法的 Safe/Idempotent 标记；对同一 PUT 与带幂等键的 POST 连续请求两次，确认结果不重复；检查 4xx/5xx 响应是否使用统一的 problem+json；用 OpenAPI 校验器对契约做静态校验并在 CI 中运行契约测试。

## 限制与风险

HTTP 方法本身不能证明无副作用：GET 是否只读取决于上游实现，不能仅凭方法名就注册为只读工具。RFC 不规定 URI 命名或版本策略，团队需自行约定并写入契约。PATCH 是否幂等取决于具体实现，须在契约中显式说明。

## 依据与生效

- RFC 9110: HTTP Semantics（GET/POST/PUT/DELETE 语义；安全与幂等定义，第 9 节）https://www.rfc-editor.org/rfc/rfc9110
- IANA HTTP Method Registry（各方法 Safe/Idempotent 标记）https://www.iana.org/assignments/http-methods
- RFC 9457: Problem Details for HTTP APIs（错误响应结构）https://www.rfc-editor.org/rfc/rfc9457
- OpenAPI Specification 3.1（接口描述格式）https://spec.openapis.org/oas/latest.html

- 适用版本：RFC/ISO/官方项目文档 2026-12 核对版；当前状态为样板 · 待业务负责人审核 · 非生产制度文件。
- 本文件为公开资料摘编与通用操作参考，不构成企业正式制度或法律意见；正式使用前须由业务与合规负责人审核并填写生效日期。
