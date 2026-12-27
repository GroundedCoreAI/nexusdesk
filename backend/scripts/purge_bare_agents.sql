-- 删除 4 条无员工档案的残留 Agent（测试残留）
-- 范围：local 租户「测试」「删除验收-1796045420779」+ test-* 租户 2 条「售后客服」
-- 判定依据：agent_profiles.employee_no IS NULL（无工号 = 非 AI 员工）
-- 单事务原子执行，失败整体回滚
BEGIN;

-- 目标集合：所有没有工号的 agent
CREATE TEMP TABLE tgt_agents ON COMMIT DROP AS
SELECT id, tenant_id, name FROM agents
 WHERE id NOT IN (SELECT agent_id FROM agent_profiles WHERE employee_no IS NOT NULL);

CREATE TEMP TABLE tgt_convs ON COMMIT DROP AS
SELECT id FROM runtime_conversations WHERE agent_id IN (SELECT id FROM tgt_agents);

CREATE TEMP TABLE tgt_apps ON COMMIT DROP AS
SELECT id FROM service_applications WHERE agent_id IN (SELECT id FROM tgt_agents);

CREATE TEMP TABLE tgt_runs ON COMMIT DROP AS
SELECT r.id FROM runtime_runs r JOIN tgt_convs c ON c.id = r.conversation_id;

\echo '=== 待删除目标 ==='
SELECT tenant_id, name FROM tgt_agents ORDER BY tenant_id, name;

-- 1) 工单链路（RESTRICT，必须先删）
DELETE FROM ticket_process_log
 WHERE ticket_id IN (SELECT id FROM tickets WHERE conversation_id IN (SELECT id FROM tgt_convs))
    OR source_run_id IN (SELECT id FROM tgt_runs);
DELETE FROM tickets_detail
 WHERE ticket_id IN (SELECT id FROM tickets WHERE conversation_id IN (SELECT id FROM tgt_convs));
DELETE FROM tickets WHERE conversation_id IN (SELECT id FROM tgt_convs);

-- 2) 渠道回执与渠道
DELETE FROM channel_receipts
 WHERE channel_id IN (SELECT id FROM channels WHERE application_id IN (SELECT id FROM tgt_apps));
DELETE FROM channels WHERE application_id IN (SELECT id FROM tgt_apps);

-- 3) 服务应用轮次与会话
DELETE FROM service_application_turns WHERE agent_id IN (SELECT id FROM tgt_agents);
DELETE FROM service_application_conversations WHERE agent_id IN (SELECT id FROM tgt_agents);

-- 4) 运行时链路
DELETE FROM handoffs WHERE conversation_id IN (SELECT id FROM tgt_convs);
DELETE FROM pending_actions WHERE conversation_id IN (SELECT id FROM tgt_convs);
DELETE FROM open_sessions WHERE conversation_id IN (SELECT id FROM tgt_convs);
DELETE FROM conversation_messages WHERE conversation_id IN (SELECT id FROM tgt_convs);
DELETE FROM runtime_runs WHERE id IN (SELECT id FROM tgt_runs);
DELETE FROM runtime_conversations WHERE id IN (SELECT id FROM tgt_convs);

-- 5) 评测、版本、团队成员、空壳档案
DELETE FROM evaluation_reports WHERE agent_id IN (SELECT id FROM tgt_agents);
DELETE FROM evaluation_cases WHERE agent_id IN (SELECT id FROM tgt_agents);
DELETE FROM ai_team_members WHERE agent_id IN (SELECT id FROM tgt_agents);
DELETE FROM agent_versions WHERE agent_id IN (SELECT id FROM tgt_agents);
DELETE FROM agent_profiles WHERE agent_id IN (SELECT id FROM tgt_agents);

-- 6) 服务应用与 agent 本体
DELETE FROM service_applications WHERE id IN (SELECT id FROM tgt_apps);
DELETE FROM agents WHERE id IN (SELECT id FROM tgt_agents);

-- 7) 清理 test-* 租户残留的组织与用户（若有）
DELETE FROM enterprise_users WHERE tenant_id IN (SELECT DISTINCT tenant_id FROM tgt_agents WHERE tenant_id LIKE 'test-%');
DELETE FROM directory_nodes WHERE tenant_id IN (SELECT DISTINCT tenant_id FROM tgt_agents WHERE tenant_id LIKE 'test-%');
DELETE FROM directory_sources WHERE tenant_id IN (SELECT DISTINCT tenant_id FROM tgt_agents WHERE tenant_id LIKE 'test-%');

\echo '=== 删除后校验 ==='
SELECT count(*) AS remaining_bare_agents FROM agents
 WHERE id NOT IN (SELECT agent_id FROM agent_profiles WHERE employee_no IS NOT NULL);
SELECT count(*) AS total_agents FROM agents;
SELECT count(*) AS total_profiles FROM agent_profiles;

COMMIT;
