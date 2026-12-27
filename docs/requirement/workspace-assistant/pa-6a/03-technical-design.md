# PA-6A · 03-technical-design

> 2026-12-19 · 依据个人助手分阶段需求

## 实施与回滚
repository.py 在 runtime_runs.config 写入服务端生成的调用元数据。team_dispatch.py 记录团队任务标识，不创建虚假父任务。 复用 JSON 字段，无迁移。回退前将未发布的全局草稿切回手动。
