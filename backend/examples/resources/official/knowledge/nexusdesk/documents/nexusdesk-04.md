# 模型配置参考指南

> 状态：样板 · 待业务负责人审核 · 非生产制度文件｜版本锚点：`00dbd514d597`（refactor/init-data-seeding）｜核对日期：2026-12-15｜生效日期：审核通过后由维护人填写

## 适用范围
模型网关集中管理 Chat、Embedding、Rerank、OCR、语音等模型连接与版本化方案。全新部署会初始化十个 OpenAI 兼容渠道（DeepSeek、豆包、千问、Kimi、智谱、混元、小米、Claude、GPT、Gemini），它们初始停用、无凭据；不会初始化默认模型、发布方案或自动绑定 Agent。

## 前置条件
服务地址必须通过 `AGENT_MODEL_GATEWAY_ALLOWED_HOSTS` 允许列表校验；该变量是追加语义，不会覆盖内置主机。保存密钥前执行迁移并重启 API 与 Worker，两者必须使用同一凭据主密钥文件（`AGENT_MODEL_CREDENTIAL_KEY_FILE`，默认 `backend/data/credentials/master.key`）。数据库和主密钥需分别备份，丢失已有密钥记录时不能重新生成替代。

## 操作步骤
1. 在渠道管理选择预设或新建连接，填写服务地址与 API Key；“直接填写 API Key”保存后不回显，留空保留原值，勾选清除才删除。凭据以 Fernet 加密保存在独立表，不进入发布快照或审计。
2. 在模型广场登记账户可用的模型标识。可通过“从渠道选择模型”读取 `/models` 列表，但列表失败或为空时仍可手填；系统不自动探测模型能力。
3. 创建方案并选择思考模式（跟随默认/开启/关闭）；仅官方 DeepSeek 渠道的指定模型支持开关，其他渠道指定开关会在保存或发布时拒绝。
4. 发布方案供 Agent 绑定；修改思考模式或凭据方式后需重新发布，绑定固定旧版本的 Agent 不会自动切换。密钥轮换对同一服务地址立即生效，改地址或协议则需重新填写密钥并发布。
5. 配置访问密钥、敏感词、审核、配额与告警。治理配置仅管理员可写，`mgw_` 外部调用密钥不能获得管理台权限。

## 验证方法
用 `/api/v1/model-gateway/catalog/{connections,models,profiles}` 检查资源状态；调用记录、统计与告警事件用于核对用量、失败与命中情况。费用为本地定价与返回用量的估算，不等于供应商对账。

## 限制与风险
本样板取自仓库文档，只描述该提交可确认的行为；历史文档中的旧口令、已移除的启动演示数据和目标态规划不能当作当前事实。实际界面、字段与权限以部署版本和运行环境为准；高风险操作应保留人工确认与审计。真实供应商能力需自行联调；Demo 与 HTTP 适配测试不代表模型质量。文本审核不等于语义安全，告警只产生站内事件，不发送邮件或外部 webhook；密钥/配额调整不追溯取消已开始的推理。

## 依据与生效

- `docs/guides/model-gateway-governance.md`
- `backend/src/agent_platform/core_platform/platform_services/model_gateway/README.md`
- `README.md#Core capabilities and architecture`

- 生效：审核通过后由维护人填写；当前状态为样板 · 待业务负责人审核 · 非生产制度文件。
