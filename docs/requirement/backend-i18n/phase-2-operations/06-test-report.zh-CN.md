> 2026-12-28 | 对照 06-test-report.md

# 测试报告
Windows、Python 3.13、隔离的 PostgreSQL 17 和 pgvector，迁移至最新版本。使用合成消息、模拟模型和渠道数据。
综合测试 110 项通过，耗时 68.74 秒。另跑 Wiki 提取回归 8 项通过，耗时 0.81 秒。11 条警告来自 Alembic 的路径分隔符默认行为。
backend/tests/test_operations_i18n.py 中 P2-UT-01 的 test_monitoring 保留自定义文本与证据。P2-UT-02 的 test_metadata 和 test_builtin_translation_resources 验证默认元数据、枚举值、菜单资源与导入名称。P2-UT-03 的 test_memory 和 test_memory_prompt_contracts 验证事实、标识、转人工、词表和长度。均通过。
P2-IT-01 的 test_http_locales 验证交替请求、模块语言覆盖和 OpenAPI 预览。数据库回归覆盖摘要滚动更新、客户记忆、菜单授权和第一阶段流程。
P2-CM-01 通过。Ruff 0.16.8 检查后端源码与测试，改动文件格式、架构和差异检查均通过。
覆盖 API、记忆、渠道适配器、菜单、工具 POST、评测、会话及 Wiki M1/M5 的相关用例。未执行完整 CI。测试变量遮蔽问题已修正，未发现阻断缺陷。
自动判断语言仍可能出错。繁体文案经离线转换和术语调整，未由母语人员验收，未连接真实模型或外部渠道。
