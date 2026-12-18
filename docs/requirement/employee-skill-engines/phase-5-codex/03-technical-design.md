> 2026-12-18 · 员工技能绑定 · Phase 5 · 03-technical-design

## 改动总览

business_capabilities/skill_library/codex_packages.py 由 applications/platform_runtime/runtime_composition.py 注入 core_platform/agent_execution/adapters/codex/adapter.py。

## 数据模型

复用版本、对象存储和运行快照，无迁移。

## 核心流程

再次查固定版本，核对对象，复用 ZIP 检查，私有目录独占写入。

## 配置

复用 Skill S3 和工作区配额。

## 模型调用路径（如涉及 LLM）

沿用 CLI stdin 和只读沙箱。

## 测试方案

见 04。

## 上线与回滚

回退前解除包绑定。

