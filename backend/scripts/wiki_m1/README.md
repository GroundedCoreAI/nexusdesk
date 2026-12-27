# NexusDesk M1 离线验证

基线 abd09f4d。仅用于研发对照。不会注册路由、读取现有知识库或调用外部模型。

## 复现

在 backend 下执行 uv sync --frozen。准备本机 PostgreSQL 独立测试库 nexusdesk_wiki_m1，使用环境配置 AGENT_DATABASE_URL 指向该库（postgresql+asyncpg）。切勿使用业务库。运行以下命令，最后一项集成测试另需在测试库完成 Alembic 迁移并设置 TEST_DATABASE_URL。

```sh
uv run python scripts/wiki_m1/run.py ../wiki-results
uv run pytest -q tests/test_wiki_m1.py
uv run pytest -q tests/test_knowledge_runtime_authorization.py tests/test_knowledge_acl.py
```

输出 wiki.md 与 benchmark.json。题目首列为期望来源编号，1–10 对应 star_after_sales，11–20 对应 star_orders，各按文件号排序。每篇作为一块，演示发布版本为 1。原文使用项目 tokens 和 Retrieval._protected_keyword_hits 在事务临时表中查询。Wiki 使用内存标题、别名、正文加权检索。两者均取前五，不比较内存与数据库的端到端性能。文档及题集指纹用于检查复跑输入。

## 结果与限制

20 篇手册生成 20 页、20 条链接。更新第一篇的退货天数后仅重新抽取一篇、重建一页。正文为可定位原文摘录。样本有明显模板，多个来源合并由独立单元测试覆盖。未运行真实模型，不能据此估算 Token 或回答准确率。

| 前五名包含全部期望来源 | PostgreSQL 关键词 | Wiki 首轮 | Wiki 调整后 |
|---|---:|---:|---:|
| 事实 |20/20|20/20|20/20|
| 跨文档 |15/15|15/15|15/15|
| 流程 |10/10|10/10|10/10|
| 无答案时返回空集 |1/5|1/5|5/5|

同题调试过滤了通用问法。无独立留出集，短问句可能失去召回。原文对照只使用受保护检索的关键词 SQL，未执行生产 ACL、向量、重排或生成。来源 ID 命中不能证明正文支持答案。跨文档回答提升 10 个百分点的门槛仍待真实模型盲评。

## 边界

Wiki 实例只面向受信任的单事件循环测试。sync 必须传完整且权威的已发布快照，read / search / directory 按所有证据的读者交集过滤。撤回、版本变化、禁用和新构建均使旧票据失效。build 返回的草稿仅供可信审核方查看。演示脚本只对固定内置语料模拟审核。冲突检查要求结构化 key/value，无法判断任意自然语言矛盾。人工备注变动须显式确认替换。

GatewayExtractor 预留无工具 GatewayChatModel 注入接口，指纹须包含供应商、模型、方案版本。正式接入前仍需持久化修订及任务、事务内重验来源和权限、接入平台授权与审核、隔离不可信 Markdown。禁止将此内存对象直接暴露为生产服务。
