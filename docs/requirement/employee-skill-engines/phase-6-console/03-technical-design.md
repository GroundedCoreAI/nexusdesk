> 2026-12-18 · 员工技能绑定 · Phase 6 · 03-technical-design

## 改动总览

frontend/src/features/agents/EmployeeSkills.tsx、ExecutionConfigSection.tsx、AgentsPage.tsx；skills/SkillsPage.tsx。

## 数据模型

不迁移。

## 核心流程

skill_library/routes.py 与 service.py 按作用域获取固定版本，候选按引擎查询。

## 配置

沿用现有引擎开关。

## 模型调用路径（如涉及 LLM）

无模型调用。

## 测试方案

见 04。

## 上线与回滚

后端先行，回退先还原页面。

