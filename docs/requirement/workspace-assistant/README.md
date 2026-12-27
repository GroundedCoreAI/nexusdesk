# Workspace 个人助手

[PA-1 资源模式](pa-1/03-technical-design.md) · [PA-6A 调用关系](pa-6a/03-technical-design.md) · [PA-4 动态解析](pa-4/03-technical-design.md) · [PA-5 运行时接入](pa-5/03-technical-design.md)

PA-5 已解除 PA-1 的全局草稿发布限制。全局模式面向员工调试、工作空间以及显式 Assistant Profile。手动模式继续固定绑定。全局发现按当前范围全可用的假设实施，细粒度权限由独立分支对接。员工与团队委派、异步回传已接入。默认助手入口与协作展示另行交付。

## 协作执行

- [PA-6B 员工与团队委派](pa-6b/03-technical-design.md)
- [PA-6C 异步等待、恢复与结果回传](pa-6c/03-technical-design.md)

部署 API 与 Worker 前将数据库升级到 Alembic 0110_delegation_queue。该迁移只添加扫描索引。回滚代码前应停止新的委派并等待未完成的任务结算，保留能够扫描等待任务的 API 实例。当前版本在过渡阶段继续使用原有运行状态，运行详情的 delegation_phase 区分派单、等待、汇总和结算。
