# PA-5 运行时接入 · 03-technical-design

员工调试和工作空间消息经 decide_ingress 或 RuntimeAdmission 调用 snapshot。Assistant Profile 保留原有准入。全局发布版本清空固定引用，草稿完整保留。客户应用、开放平台和团队调用默认拒绝使用全局版本。切回手动后重新发布即可回退，无数据库迁移。

RuntimeFactory.tools_for_run 组装共同工具。数据库 GET 依次检查运行身份、运行策略、有效租约、用户状态、授权修订、当前版本与持久化快照、参数和网络出口。先记决策再解析凭据，不跟随重定向。内置查询沿用原有授权与知识库 ACL。受保护知识库仍受既有引擎门禁约束。

Codex CLI 在私有 CODEX_HOME 注册仅监听 127.0.0.1 的临时 MCP 服务。仅接受带单次运行令牌的 POST，校验 Host，拒绝浏览器 Origin。只列举只读工具，限制请求 64 KiB、并发 8、调用 30 次。终止、取消和启动失败均关闭监听。CLI 不接收连接器凭据。
