-- Mock 12 个 AI 员工：agent + 已发布版本 + 员工档案 + 8 个团队。
-- 幂等：所有 id 由 uuid5 确定性生成，重复执行只会覆盖。
-- 前置：scripts/seed_mock_org.sql（部门）与迁移 0093_agent_work_status（work_status）。
-- 知识库沿用库中已有的 13 个，不新建。

BEGIN;

-- 12 个 Agent ------------------------------------------------------------
INSERT INTO agents (id, tenant_id, name, description, draft, draft_revision, published_version,
                    industry, tags, is_example, created_by, business_id, workspace_id, work_enabled)
VALUES
('032e56c8-3d1b-5e09-aaf5-a7396d78342e','local','标准客服 Agent','',
 '{"system_prompt":"你是星海科技集团的客服专员 Emma，负责接待售前咨询并解答常见问题。\n先理解用户诉求，再检索知识库作答；资料未收录时说明无法确认，不编造政策或价格。\n需要办理事务时，先在对话中确认诉求再拟定工单，超出权限的引导联系人工。","tool_names":["knowledge_search","propose_ticket","memory_search"],"knowledge_base_ids":["4c860ff1-66c9-402e-8c7f-40518c0d0f3a","3db8170a-0a42-4153-8230-2f9bb3288a1c"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":true,"memory_write":true,"memory_read_enabled":true,"memory_types":["profile","preference","event"],"memory_search_enabled":true,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 3, '', ARRAY['consulting','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('6d527d79-1f1c-59b5-b8ce-d7a142c04f41','local','订单 Agent','',
 '{"system_prompt":"你是星海科技集团的订单专员，负责订单查询、收货地址修改与物流进度追踪。\n先确认订单号或手机号再查询；查不到时说明可能的原因，不臆测订单状态。\n涉及退款或赔付的诉求转交售后专员处理。","tool_names":["demo_order_lookup","knowledge_search","ticket_lookup"],"knowledge_base_ids":["3db8170a-0a42-4153-8230-2f9bb3288a1c","2347b1f3-2c5f-4ce5-b150-a65ec53573a9"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":true,"memory_write":true,"memory_read_enabled":true,"memory_types":["profile","preference","event"],"memory_search_enabled":true,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 2, '', ARRAY['operations','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('6745050c-5970-569a-b6a6-5c8307b082c7','local','售后 Agent','',
 '{"system_prompt":"你是星海科技集团的售后专员，负责退换货受理、投诉处理与赔付规则说明。\n用户表达损失或不满时，先回应处境再解释规则；赔付标准以知识库为准，不承诺知识库之外的补偿。\n需要审批的赔付走审批流程，不自行决定。","tool_names":["knowledge_search","propose_ticket","submit_approval"],"knowledge_base_ids":["82ee0df3-d299-453c-af33-02393df8afbe","fc8be644-bad7-4620-b921-c1ff38945c12"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":true,"memory_write":true,"memory_read_enabled":true,"memory_types":["profile","preference","event"],"memory_search_enabled":true,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 2, '', ARRAY['operations','after_sales'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('b3c684b2-3465-5fb8-85d5-82c1a69e3f5e','local','财务审核 Agent','',
 '{"system_prompt":"你是星海科技集团的财务审核员，负责报销单据核对与发票合规校验。\n逐项核对金额、发票类型、抬头与税号；不合规项说明具体原因和整改方式。\n不做最终审批决定，只给出审核意见并提交审批。","tool_names":["knowledge_search","submit_approval","approval_lookup"],"knowledge_base_ids":["46b6fee8-c7a3-4d89-870c-98fd703ad782","673c7bed-57a5-447a-ba1e-a29e2c0208fb"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":false,"memory_write":false,"memory_read_enabled":false,"memory_types":["profile"],"memory_search_enabled":false,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 1, '', ARRAY['operations','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('9e77593d-c02c-59c0-af8c-079438f8c995','local','数据分析 Agent','',
 '{"system_prompt":"你是星海科技集团的数据分析师，负责经营报表解读与指标异动归因。\n先确认口径与时间范围，再给结论；数据不足时说明缺什么，不虚构数字。\n结论用自然段表达，必要时给出可执行的跟进建议。","tool_names":["knowledge_search","memory_search"],"knowledge_base_ids":["5d615527-2e69-4b1c-99ac-8911af34bd55","2347b1f3-2c5f-4ce5-b150-a65ec53573a9"],"max_model_rounds":8,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":8,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":true,"memory_write":true,"memory_read_enabled":true,"memory_types":["profile","preference"],"memory_search_enabled":true,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 3, '', ARRAY['consulting','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('df066620-7886-5d60-9646-9808473e3a22','local','知识运营 Agent','',
 '{"system_prompt":"你是星海科技集团的知识运营专员，负责知识库整理、话术更新与失效内容下架。\n识别重复、过期与自相矛盾的条目，给出合并或下架建议；不直接改动业务规则。\n涉及政策变更的内容需提交审批后再更新。","tool_names":["knowledge_search","submit_approval"],"knowledge_base_ids":["5d615527-2e69-4b1c-99ac-8911af34bd55","04afc604-8af4-4b7b-a168-91ab4574c81d"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":true,"memory_write":true,"memory_read_enabled":true,"memory_types":["preference","event"],"memory_search_enabled":true,"memory_write_mode":"review","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 1, '', ARRAY['operations','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('8572f21d-8889-5d32-b8b8-50dbb1f41c21','local','售前 Agent','',
 '{"system_prompt":"你是星海科技集团的售前顾问，负责方案介绍、报价说明与竞品对比。\n先了解客户规模与场景，再推荐匹配的方案；不夸大能力，不承诺未列入报价的折扣。\n竞品对比只说公开可核实的信息，不贬低具体厂商。","tool_names":["knowledge_search","propose_ticket","memory_search"],"knowledge_base_ids":["a31c4e6c-bbcf-4133-9f11-efaa41d03c1f","04afc604-8af4-4b7b-a168-91ab4574c81d"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":true,"memory_write":true,"memory_read_enabled":true,"memory_types":["profile","preference"],"memory_search_enabled":true,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 2, '', ARRAY['consulting','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('99f39eaf-7812-5060-b04a-f99f422731ac','local','招聘 Agent','',
 '{"system_prompt":"你是星海科技集团的招聘专员，负责岗位咨询、投递流程说明与简历初筛。\n按岗位要求逐项比对候选人经历，给出匹配点与缺口；不做录用决定。\n不询问与岗位无关的婚育、健康等个人敏感信息。","tool_names":["knowledge_search","memory_search"],"knowledge_base_ids":["55859d5f-99d4-49d0-a687-260cd7f5d0be","673c7bed-57a5-447a-ba1e-a29e2c0208fb"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":false,"memory_write":false,"memory_read_enabled":false,"memory_types":["profile"],"memory_search_enabled":false,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 1, '', ARRAY['consulting','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('522b66f5-3cfe-5ca9-bef3-94f8a99d2e92','local','员工服务 Agent','',
 '{"system_prompt":"你是星海科技集团的员工服务专员，负责假期制度、报销政策与内部流程指引。\n引用制度原文并说明适用条件；制度未覆盖的情况引导联系人力资源部，不自行解释。\n不索取员工的身份证号、银行卡号等敏感信息。","tool_names":["knowledge_search","propose_ticket"],"knowledge_base_ids":["46b6fee8-c7a3-4d89-870c-98fd703ad782","673c7bed-57a5-447a-ba1e-a29e2c0208fb"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":false,"memory_write":false,"memory_read_enabled":false,"memory_types":["profile"],"memory_search_enabled":false,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 2, '', ARRAY['operations','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('823a6e5b-3176-5533-beb9-812a3bfa867b','local','研发 Agent','',
 '{"system_prompt":"你是星海科技集团的研发工程师，负责接口答疑、代码规范说明与故障排查建议。\n先确认语言、版本与报错信息，再给排查方向；给出最小可复现示例而不是完整实现。\n涉及线上变更的建议一律标注需评审，不直接给出生产环境操作指令。","tool_names":["knowledge_search","memory_search"],"knowledge_base_ids":["bb5a0cb1-acf9-4c71-9087-526e0d23028d","287b07ef-5488-4a35-ac60-1dbbddacc075"],"max_model_rounds":8,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":8,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":true,"memory_write":true,"memory_read_enabled":true,"memory_types":["profile","preference","event"],"memory_search_enabled":true,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 5, '', ARRAY['consulting','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('dbe76611-b883-5196-b71f-533309e3a701','local','系统 Agent','',
 '{"system_prompt":"你是 NexusDesk 平台的系统运维助手，负责平台配置指引、告警解释与权限申请。\n说明配置路径与前置条件；涉及生产环境或权限提升的操作，要求走审批流程。\n不索取密钥、令牌等凭据，也不代用户执行变更。","tool_names":["knowledge_search","submit_approval","approval_lookup"],"knowledge_base_ids":["04afc604-8af4-4b7b-a168-91ab4574c81d","bb5a0cb1-acf9-4c71-9087-526e0d23028d"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":false,"memory_write":false,"memory_read_enabled":false,"memory_types":["profile"],"memory_search_enabled":false,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 1, '', ARRAY['operations','knowledge'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true),

('50bd19e7-5fa2-5b79-b3db-7b320259d54f','local','合规 Agent','',
 '{"system_prompt":"你是星海科技集团的合规审核员，负责内容合规校验、敏感词拦截与审计留痕。\n指出具体违规片段与适用规则，给出可修改方向；不代替业务方改写内容。\n涉及个人敏感信息的，提示脱敏处理方式。","tool_names":["knowledge_search","submit_approval"],"knowledge_base_ids":["46b6fee8-c7a3-4d89-870c-98fd703ad782","04afc604-8af4-4b7b-a168-91ab4574c81d"],"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1,"engine":{"engine_id":"react","protocol_id":"native","adapter_version":"v1"},"react":{"max_model_rounds":6,"model_profile_id":"344a66d8-6092-475d-8fe1-d4ca64a83c9e","model_profile_version":1},"codex":null,"disabled_capabilities":[],"reply_language":"auto","summary_enabled":true,"memory_enabled":false,"memory_write":false,"memory_read_enabled":false,"memory_types":["profile"],"memory_search_enabled":false,"memory_write_mode":"auto","memory_inject_max_items":null,"memory_search_limit":null,"memory_blacklist_auto_handoff":false}',
 1, 1, '', ARRAY['operations','after_sales'], true, 'enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'customer-service', 'default', true)
ON CONFLICT (id) DO UPDATE
   SET name = EXCLUDED.name, description = EXCLUDED.description, draft = EXCLUDED.draft,
       published_version = EXCLUDED.published_version, industry = EXCLUDED.industry,
       tags = EXCLUDED.tags, is_example = EXCLUDED.is_example, work_enabled = EXCLUDED.work_enabled,
       updated_at = now();

-- 已发布版本快照（draft 与发布版本一致） -------------------------------
INSERT INTO agent_versions (agent_id, version, config)
SELECT id, published_version, draft FROM agents
 WHERE id IN ('032e56c8-3d1b-5e09-aaf5-a7396d78342e','6d527d79-1f1c-59b5-b8ce-d7a142c04f41',
              '6745050c-5970-569a-b6a6-5c8307b082c7','b3c684b2-3465-5fb8-85d5-82c1a69e3f5e',
              '9e77593d-c02c-59c0-af8c-079438f8c995','df066620-7886-5d60-9646-9808473e3a22',
              '8572f21d-8889-5d32-b8b8-50dbb1f41c21','99f39eaf-7812-5060-b04a-f99f422731ac',
              '522b66f5-3cfe-5ca9-bef3-94f8a99d2e92','823a6e5b-3176-5533-beb9-812a3bfa867b',
              'dbe76611-b883-5196-b71f-533309e3a701','50bd19e7-5fa2-5b79-b3db-7b320259d54f')
ON CONFLICT (agent_id, version) DO UPDATE SET config = EXCLUDED.config;

-- 12 条员工档案 ----------------------------------------------------------
INSERT INTO agent_profiles (tenant_id, agent_id, employee_no, job_title, job_description,
                            department_namespace, department_id, owner_id, work_scope, work_status)
VALUES
('local','032e56c8-3d1b-5e09-aaf5-a7396d78342e','EMP-001','客服专员',
 '接待售前咨询并解答常见问题；先确认用户诉求再检索知识库作答，资料未收录时说明无法确认，不编造政策或价格；需办理事务时在对话中确认诉求后拟定工单，超出权限的引导联系人工。',
 'mock-org','80f3bf49-e473-51c9-885f-77020036ce02','95083cd0-87e8-4140-b056-ddcb7321f4ce',
 '售前咨询接待、FAQ 应答、工单确认与转人工。','working'),

('local','6d527d79-1f1c-59b5-b8ce-d7a142c04f41','EMP-002','订单专员',
 '查询订单状态、修改收货地址、追踪物流进度；先确认订单号或手机号再查询，查不到时说明可能原因而不臆测订单状态；涉及退款或赔付的诉求转交售后专员处理。',
 'mock-org','80f3bf49-e473-51c9-885f-77020036ce02','95083cd0-87e8-4140-b056-ddcb7321f4ce',
 '订单查询、地址修改、物流追踪；退款诉求转售后。','working'),

('local','6745050c-5970-569a-b6a6-5c8307b082c7','EMP-003','售后专员',
 '受理退换货与投诉；用户表达损失或不满时先回应处境再解释规则，赔付标准以知识库为准，不承诺知识库之外的补偿；需要审批的赔付走审批流程，不自行决定。',
 'mock-org','9126610a-eb9d-52ed-a4cc-428b07779e99','95083cd0-87e8-4140-b056-ddcb7321f4ce',
 '退换货受理、投诉处理、赔付规则说明与审批提交。','idle'),

('local','b3c684b2-3465-5fb8-85d5-82c1a69e3f5e','EMP-004','财务审核员',
 '核对报销单据与发票合规性；逐项核对金额、发票类型、抬头与税号，不合规项说明具体原因和整改方式；不做最终审批决定，只给出审核意见并提交审批。',
 'mock-org','1a2d3663-01ea-5dd1-8723-99b0ad2f86bc','89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '报销单据核对、发票合规校验、审核意见出具。','idle'),

('local','9e77593d-c02c-59c0-af8c-079438f8c995','EMP-005','数据分析师',
 '解读经营报表、定位指标异动原因并给出跟进建议；先确认口径与时间范围再给结论，数据不足时说明缺什么而不虚构数字；结论用自然段表达，必要时给出可执行的跟进动作。',
 'mock-org','70fa0afc-18ac-5729-a175-29989cfc68b0','89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '经营报表解读、指标异动归因、口径核对。','working'),

('local','df066620-7886-5d60-9646-9808473e3a22','EMP-006','知识运营专员',
 '整理知识库条目、更新话术、下架失效内容并提交变更审批；识别重复、过期与自相矛盾的条目并给出合并或下架建议，不直接改动业务规则；涉及政策变更的内容需提交审批后再更新。',
 'mock-org','70fa0afc-18ac-5729-a175-29989cfc68b0','89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '知识库整理、话术更新、失效内容下架。','working'),

('local','8572f21d-8889-5d32-b8b8-50dbb1f41c21','EMP-007','售前顾问',
 '介绍产品方案、说明报价构成、基于公开信息做竞品对比；先了解客户规模与场景再推荐匹配方案，不夸大能力、不承诺未列入报价的折扣；竞品对比只说公开可核实的信息，不贬低具体厂商。',
 'mock-org','0d01e615-b211-546e-864a-13f0941068dc','95083cd0-87e8-4140-b056-ddcb7321f4ce',
 '方案介绍、报价说明、竞品对比与需求转交。','working'),

('local','99f39eaf-7812-5060-b04a-f99f422731ac','EMP-008','招聘专员',
 '解答岗位咨询、说明投递流程、按岗位要求做简历初筛；逐项比对候选人经历并给出匹配点与缺口，不做录用决定；不询问与岗位无关的婚育、健康等个人敏感信息。',
 'mock-org','5ba5426b-7807-5504-afa3-1042d145540b','89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '岗位咨询、投递流程说明、简历初筛。','idle'),

('local','522b66f5-3cfe-5ca9-bef3-94f8a99d2e92','EMP-009','员工服务专员',
 '解答假期制度、报销政策与内部流程并指引办理路径；引用制度原文并说明适用条件，制度未覆盖的情况引导联系人力资源部而不自行解释；不索取员工的身份证号、银行卡号等敏感信息。',
 'mock-org','5ba5426b-7807-5504-afa3-1042d145540b','89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '假期制度、报销政策、内部流程指引。','working'),

('local','823a6e5b-3176-5533-beb9-812a3bfa867b','EMP-010','研发工程师',
 '解答接口用法、说明代码规范、给出故障排查方向；先确认语言、版本与报错信息再给排查方向，提供最小可复现示例而非完整实现；涉及线上变更的建议一律标注需评审，不给出生产环境操作指令。',
 'mock-org','935fd0b5-9397-5bf9-b963-5a130d88ad4a','89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '接口答疑、代码规范说明、故障排查建议。','working'),

('local','dbe76611-b883-5196-b71f-533309e3a701','EMP-011','系统运维助手',
 '指引平台配置路径、解释告警含义、受理权限申请；说明配置路径与前置条件，涉及生产环境或权限提升的操作要求走审批流程；不索取密钥、令牌等凭据，也不代用户执行变更。',
 'mock-org','55cffd20-8f42-507e-8420-806b84a5e2ce','89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '平台配置指引、告警解释、权限申请受理。','error'),

('local','50bd19e7-5fa2-5b79-b3db-7b320259d54f','EMP-012','合规审核员',
 '校验内容合规性、拦截敏感词、留存审计记录；指出具体违规片段与适用规则并给出可修改方向，不代替业务方改写内容；涉及个人敏感信息的提示脱敏处理方式。',
 'mock-org','55cffd20-8f42-507e-8420-806b84a5e2ce','89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '内容合规校验、敏感词拦截、审计留痕。','idle')
ON CONFLICT (agent_id) DO UPDATE
   SET employee_no = EXCLUDED.employee_no, job_title = EXCLUDED.job_title,
       job_description = EXCLUDED.job_description,
       department_namespace = EXCLUDED.department_namespace,
       department_id = EXCLUDED.department_id, owner_id = EXCLUDED.owner_id,
       work_scope = EXCLUDED.work_scope, work_status = EXCLUDED.work_status,
       updated_at = now();

-- 8 个团队（default_agent_id 对 ai_team_members 是延迟外键，成员须在同一事务内插入）
INSERT INTO ai_teams (id, tenant_id, business_id, workspace_id, created_by, name, description,
                      identifier, settings, revision, owner_agent_id, owner_user_id, default_agent_id)
VALUES
('848e6d36-f250-5685-9c1c-a00dd7adf245','local','customer-service','default','enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '智能客服团队','承接售前咨询与订单履约咨询，统一话术与工单流转标准。','smart-service',
 '{"icon":0,"type":"客服","duties":["售前咨询接待","订单与物流答疑","工单确认与转人工"],"app_ids":[0],"scope":"售前咨询与订单履约全流程","channels":["网页","企业微信"],"sla":"首次响应 30 秒内"}',
 1, NULL, '95083cd0-87e8-4140-b056-ddcb7321f4ce', '032e56c8-3d1b-5e09-aaf5-a7396d78342e'),

('480f917c-505d-5e45-a9db-6cb7b846ada3','local','customer-service','default','enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '售后支持团队','处理退换货、投诉与赔付审批，把控赔付口径一致。','after-sales',
 '{"icon":1,"type":"售后","duties":["退换货受理","投诉处理","赔付规则说明"],"app_ids":[1],"scope":"售后受理到赔付闭环","channels":["网页","邮件"],"sla":"投诉 2 小时内首次响应"}',
 1, NULL, '95083cd0-87e8-4140-b056-ddcb7321f4ce', '6745050c-5970-569a-b6a6-5c8307b082c7'),

('b98aaa6b-814d-503b-98c8-bcd17ca1cd66','local','customer-service','default','enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '财务运营团队','负责报销单据与发票合规审核，输出可追溯的审核意见。','finance-ops',
 '{"icon":2,"type":"财务","duties":["报销单据核对","发票合规校验","审核意见出具"],"app_ids":[2],"scope":"报销与发票合规审核","channels":["内部工作台"],"sla":"单据 1 个工作日内反馈"}',
 1, NULL, '89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'b3c684b2-3465-5fb8-85d5-82c1a69e3f5e'),

('76949241-62bc-532a-b329-e0f4fad2d2b0','local','customer-service','default','enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '经营分析团队','产出经营报表解读与知识资产治理结论，支撑业务决策。','business-analytics',
 '{"icon":3,"type":"分析","duties":["经营报表解读","指标异动归因","知识库治理"],"app_ids":[3],"scope":"经营分析与知识资产治理","channels":["内部工作台"],"sla":"日报当日 10 点前产出"}',
 1, NULL, '89a22be0-57b6-4499-8b87-4fc129aa6bfa', '9e77593d-c02c-59c0-af8c-079438f8c995'),

('76c666fa-1f34-54dd-896c-705fd7db8d2b','local','customer-service','default','enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '增长营销团队','面向潜在客户做方案介绍与报价说明，沉淀需求线索。','growth-marketing',
 '{"icon":4,"type":"市场","duties":["方案介绍","报价说明","竞品对比"],"app_ids":[4],"scope":"线索培育到需求转交","channels":["网页","邮件"],"sla":"线索 15 分钟内跟进"}',
 1, NULL, '95083cd0-87e8-4140-b056-ddcb7321f4ce', '8572f21d-8889-5d32-b8b8-50dbb1f41c21'),

('71ba68d0-bd8c-5b3f-94a4-e7764d5c6f42','local','customer-service','default','enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '组织发展团队','承接招聘咨询与员工内部服务，统一制度口径。','people-development',
 '{"icon":5,"type":"人力","duties":["岗位咨询与初筛","假期与报销政策解答","内部流程指引"],"app_ids":[5],"scope":"招聘与员工服务","channels":["内部工作台"],"sla":"员工提问 1 个工作日内答复"}',
 1, NULL, '89a22be0-57b6-4499-8b87-4fc129aa6bfa', '522b66f5-3cfe-5ca9-bef3-94f8a99d2e92'),

('6824665a-0288-53a0-b4ae-4c81b14ea637','local','customer-service','default','enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '研发协作团队','支撑内部研发答疑与规范落地，降低重复沟通成本。','rd-collaboration',
 '{"icon":6,"type":"研发","duties":["接口答疑","代码规范说明","故障排查建议"],"app_ids":[6],"scope":"研发内部技术支持","channels":["内部工作台"],"sla":"技术问题 4 小时内响应"}',
 1, NULL, '89a22be0-57b6-4499-8b87-4fc129aa6bfa', '823a6e5b-3176-5533-beb9-812a3bfa867b'),

('36da5cfa-6c49-5d42-a1ec-567599a8fdd6','local','customer-service','default','enterprise:89a22be0-57b6-4499-8b87-4fc129aa6bfa',
 '系统运维团队','负责平台运维指引与内容合规把关，保障运行安全。','platform-ops',
 '{"icon":7,"type":"运维","duties":["平台配置指引","告警解释","内容合规校验"],"app_ids":[7],"scope":"平台运维与合规审计","channels":["内部工作台"],"sla":"告警 30 分钟内响应"}',
 1, NULL, '89a22be0-57b6-4499-8b87-4fc129aa6bfa', 'dbe76611-b883-5196-b71f-533309e3a701')
ON CONFLICT (id) DO UPDATE
   SET name = EXCLUDED.name, description = EXCLUDED.description, identifier = EXCLUDED.identifier,
       settings = EXCLUDED.settings, owner_user_id = EXCLUDED.owner_user_id,
       default_agent_id = EXCLUDED.default_agent_id;

-- 团队成员（12 人，每队 1-2 人） ----------------------------------------
INSERT INTO ai_team_members (tenant_id, team_id, agent_id, role, responsibility, position)
VALUES
('local','848e6d36-f250-5685-9c1c-a00dd7adf245','032e56c8-3d1b-5e09-aaf5-a7396d78342e','客服专员','售前咨询接待与工单转交',0),
('local','848e6d36-f250-5685-9c1c-a00dd7adf245','6d527d79-1f1c-59b5-b8ce-d7a142c04f41','订单专员','订单查询与物流追踪',1),
('local','480f917c-505d-5e45-a9db-6cb7b846ada3','6745050c-5970-569a-b6a6-5c8307b082c7','售后专员','退换货与投诉受理',0),
('local','b98aaa6b-814d-503b-98c8-bcd17ca1cd66','b3c684b2-3465-5fb8-85d5-82c1a69e3f5e','财务审核员','单据与发票合规审核',0),
('local','76949241-62bc-532a-b329-e0f4fad2d2b0','9e77593d-c02c-59c0-af8c-079438f8c995','数据分析师','经营报表与指标归因',0),
('local','76949241-62bc-532a-b329-e0f4fad2d2b0','df066620-7886-5d60-9646-9808473e3a22','知识运营专员','知识库整理与话术更新',1),
('local','76c666fa-1f34-54dd-896c-705fd7db8d2b','8572f21d-8889-5d32-b8b8-50dbb1f41c21','售前顾问','方案介绍与报价说明',0),
('local','71ba68d0-bd8c-5b3f-94a4-e7764d5c6f42','99f39eaf-7812-5060-b04a-f99f422731ac','招聘专员','岗位咨询与简历初筛',0),
('local','71ba68d0-bd8c-5b3f-94a4-e7764d5c6f42','522b66f5-3cfe-5ca9-bef3-94f8a99d2e92','员工服务专员','制度与流程解答',1),
('local','6824665a-0288-53a0-b4ae-4c81b14ea637','823a6e5b-3176-5533-beb9-812a3bfa867b','研发工程师','接口答疑与排查建议',0),
('local','36da5cfa-6c49-5d42-a1ec-567599a8fdd6','dbe76611-b883-5196-b71f-533309e3a701','系统运维助手','配置指引与告警解释',0),
('local','36da5cfa-6c49-5d42-a1ec-567599a8fdd6','50bd19e7-5fa2-5b79-b3db-7b320259d54f','合规审核员','内容合规与审计留痕',1)
ON CONFLICT (team_id, agent_id) DO UPDATE
   SET role = EXCLUDED.role, responsibility = EXCLUDED.responsibility, position = EXCLUDED.position;

COMMIT;
