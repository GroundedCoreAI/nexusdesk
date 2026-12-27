-- 彻底删除 local 租户下 19 个旧行业案例 agent（is_example = true）。
-- 范围：agent + 版本 + 历史会话/运行 + 引用它们的服务应用与渠道。
-- 保留：知识库（agents.draft 只是 JSON 引用，删除 agent 不会级联到知识库）。
-- 全程单事务，任一步失败即整体回滚。执行前请先 pg_dump 备份。

BEGIN;

-- 目标集合 ---------------------------------------------------------------
CREATE TEMP TABLE tgt_agents ON COMMIT DROP AS
    SELECT id FROM agents WHERE tenant_id = 'local' AND is_example;

CREATE TEMP TABLE tgt_apps ON COMMIT DROP AS
    SELECT id FROM service_applications WHERE agent_id IN (SELECT id FROM tgt_agents);

CREATE TEMP TABLE tgt_channels ON COMMIT DROP AS
    SELECT id FROM channels WHERE application_id IN (SELECT id FROM tgt_apps);

CREATE TEMP TABLE tgt_conversations ON COMMIT DROP AS
    SELECT id FROM runtime_conversations WHERE agent_id IN (SELECT id FROM tgt_agents);

CREATE TEMP TABLE tgt_runs ON COMMIT DROP AS
    SELECT r.id FROM runtime_runs r JOIN tgt_conversations c ON c.id = r.conversation_id;

CREATE TEMP TABLE tgt_tickets ON COMMIT DROP AS
    SELECT id FROM tickets WHERE conversation_id IN (SELECT id FROM tgt_conversations);

-- 1) 工单链路（tickets / ticket_process_log 对会话与运行是 RESTRICT，必须先删）
DELETE FROM ticket_process_log WHERE ticket_id IN (SELECT id FROM tgt_tickets)
    OR source_run_id IN (SELECT id FROM tgt_runs);
DELETE FROM tickets_detail WHERE ticket_id IN (SELECT id FROM tgt_tickets);
DELETE FROM tickets WHERE id IN (SELECT id FROM tgt_tickets);

-- 2) 渠道（channels 对 service_applications 是 RESTRICT；回执对渠道是 NO ACTION）
DELETE FROM channel_receipts WHERE channel_id IN (SELECT id FROM tgt_channels);
DELETE FROM channels WHERE id IN (SELECT id FROM tgt_channels);

-- 3) 服务应用轮次（agent_id 为 NO ACTION）
DELETE FROM service_application_turns WHERE agent_id IN (SELECT id FROM tgt_agents);

-- 4) 运行记录与会话（runtime_runs.conversation_id 为 NO ACTION，先删 run 再删会话）
DELETE FROM runtime_runs WHERE id IN (SELECT id FROM tgt_runs);
DELETE FROM runtime_conversations WHERE id IN (SELECT id FROM tgt_conversations);

-- 5) 服务应用（级联 connections / skills / traces / versions / conversations）
DELETE FROM service_applications WHERE id IN (SELECT id FROM tgt_apps);

-- 6) agent 版本与 agent 本体（agent_profiles 为 CASCADE）
DELETE FROM agent_versions WHERE agent_id IN (SELECT id FROM tgt_agents);
DELETE FROM agents WHERE id IN (SELECT id FROM tgt_agents);

COMMIT;
