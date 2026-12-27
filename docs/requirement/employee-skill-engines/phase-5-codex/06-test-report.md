> 2026-12-18 · 员工技能绑定 · Phase 5 · 06-test-report

## 1. 测试范围与环境

按 04 在 Linux 容器与独立 PostgreSQL 验证。

## 2. 执行总览

Linux 77 项、重复路径单测和数据库集成测试各 1 项通过。

## 3. 单元测试（PN-UT）逐条结果

P5-UT-01 test_skill_package_importing.py 拒绝路径冲突、符号链接和越界。test_codex_adapter_unit.py 验证准备失败不调用 Host。

## 4. 集成测试（PN-IT）逐条结果

P5-IT-01 test_employee_package_options_by_engine 验证绑定、作用域、版本和损坏对象。模拟 S3、安装、主机及凭据。真实 S3 另读 17 个包。隔离 CLI 0.120.0 配本地模拟 Responses 接口，自动发现摘要，显式调用读到 SKILL.md。

## 5. 通用核对项（PN-CM）逐条结果

P5-CM-01 变更文件 Ruff 和架构门禁通过。

## 6. 回归范围

CLI 注册、原生参数、员工绑定。

## 7. 迭代中发现并修复的缺陷

测试容器源码挂载修正后通过。

## 8. 残留风险

shell 读取参考文件受 bwrap 命名空间限制，未验证脚本执行。

## 9. CI 证据（可选，非阶段验收门禁）

未跑 CI。

## 附录 A 本地执行输出快照（YYYY-MM-DD，工作目录 `backend/`）

77 passed + 1 passed + 1 passed。

