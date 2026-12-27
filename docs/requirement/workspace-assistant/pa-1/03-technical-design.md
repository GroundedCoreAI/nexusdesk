# PA-1 · 03-technical-design

> 2026-12-19 · 依据个人助手分阶段需求

## 实施与回滚
AgentsPage.tsx 编辑 resource_mode，config_models.py 默认 manual，publishing.py 拒绝发布 global。 复用 JSON 字段，无迁移。回退前将未发布的全局草稿切回手动。
