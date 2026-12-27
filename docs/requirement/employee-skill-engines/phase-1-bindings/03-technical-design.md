> 2026-12-18 · 员工技能绑定 · Phase 1–4 · 03-technical-design

## 改动总览

backend/src/agent_platform/business_capabilities/skill_library 下 routes.py、service.py、agent_bindings.py。

## 数据模型

复用 skill_refs 和 skill_versions.package_id，无迁移。

## 核心流程

候选查最新，agent_config/service.py 和 publishing.py 按固定版本校验。

## 配置

engine 默认 react，codex_cli 对应 cli_exec。

## 模型调用路径（如涉及 LLM）

只拼接指令。

## 测试方案

见 04。

## 上线与回滚

回退前移除包绑定。

