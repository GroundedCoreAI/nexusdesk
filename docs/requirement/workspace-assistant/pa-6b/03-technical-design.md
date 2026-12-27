# PA-6B 员工与团队委派 · 03-technical-design

RuntimeFactory 在符合条件的运行上组合 DelegationTools。ReAct 与 CLI 共用 search_employees、search_teams、delegate_employee、delegate_team、get_task_result、cancel_task。CLI 在本次运行私有的 MCP 配置内只对三个内部变更工具设置逐项自动审批。HTTP 外呼仍限受控只读。服务令牌、外部应用、已委派的子任务、受保护知识库运行均不提供委派工具。

服务端校验当前租户、所有者、角色、工作空间、授权修订和执行租约，复用现有员工版本和 team_dispatch。每个父任务最多四个委派请求，单次团队任务仍遵守原版最多十个成员分工的约束。按父任务、工具名称和校验后的参数生成稳定任务 ID，持有父记录锁时在同一事务提交任务并登记。成员与汇总都关联真实根任务、父任务及团队任务。附件沿用 Material 文本格式，支持 txt、md、csv、json，最多三份，仍受消息长度限制。
