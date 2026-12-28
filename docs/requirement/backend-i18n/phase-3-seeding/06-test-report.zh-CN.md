> 已完成 | 2026-12-28 | 04 测试计划及本地执行结果

# 测试报告
Codex 在 Windows 和 Python 3.13.14 下分组运行 pytest，使用临时 PostgreSQL 17、pgvector、Alembic 最新迁移和合成租户，未调用外部模型。

## 结果
去重后 160 项通过，2 项因已有条件跳过。主回归组通过 112 项，补充组通过 40 项并跳过 2 项。33 项复测增加了 2 项数据库用例，16 项复测增加了 6 项分块和评分用例。重复用例只计算一次。

|用例|证据，默认位于 backend/tests|预期和实际结果|
|---|---|---|
|P3-IT-01 / FR-1|test_quickstart_assistants.py、test_quickstart_catalog.py、test_seed_i18n.py|重复导入保留资源标识及人工修改，拒绝接管无关同名资源。|
|P3-UT-01 / FR-2|test_seed_i18n.py、test_enterprise_identity.py、test_run_prompt.py|演示及操作员消息语言正确，标识保持不变。|
|P3-IT-02 / FR-2|test_platform_postgres.py、test_seed_i18n.py、test_service_extensions.py、test_runtime_postgres.py|选取的转人工、工单确认、事件持久化、运行时和评分检查通过。|
|P3-UT-02 / FR-3|test_seed_i18n.py 源码及资源样例|无效源码和翻译触发预期诊断。|
|P3-CM-01 / AC-1–3|Ruff 0.16.8、scripts/check_architecture.py、scripts/check_backend_i18n.py、git diff --check、CI YAML 解析|均通过。格式检查覆盖 43 个改动的 Python 文件。扫描 468 个文件，11 个文件共保留 44 处已说明原因的例外。|

## 缺陷与退出条件
D-1 Windows 清理临时包时文件仍打开，在链接前关闭文件后消除 WinError 32。D-2 旧团队升级时只与当前语言文案比较，改为匹配已保存的初始化语言版本后恢复重复导入。两项均在首次失败后复测通过。

测试范围内无已知未解决 P0 或 P1。Alembic 提示 path_separator 弃用警告。渠道发布尚不能声明 propose_ticket，test_memory_events_postgres.py 第 414 行跳过 P3-IT-01 和 P3-IT-05。直接确认和记忆测试仅覆盖服务层。尚未验证完整 CI 和真实模型。
