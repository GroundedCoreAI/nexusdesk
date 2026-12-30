> 2026-12-28 | 对照 06-test-report.md

# 测试报告
Windows、Python 3.13.14、临时 PostgreSQL 17 和 pgvector，迁移至 Alembic head。合成数据与模拟网关。22 项通过，无跳过，耗时 28.51 秒，7 条 Alembic path_separator 弃用警告。
P1-UT-01 偏好和客户语言、P1-UT-02 Wiki 提示和引用、P1-IT-01 三语往返和错误导入、P1-IT-02 数据库双写和模拟渠道写入均通过。详见 test_backend_i18n.py、test_wiki_m5.py、test_platform_postgres.py 的工作簿测试及会话结果和版本回归。
P1-CM-01 Ruff 0.16.8 全量静态检查、10 个改动文件格式、架构与差异检查通过。原 37 个格式问题剩余 36 个。已修复重复列、未知列和等号开头文本问题。短文本识别可能有误。未连接外部渠道或真实模型，未执行全量 CI。
