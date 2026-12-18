> 2026-12-18 · 员工技能绑定 · Phase 1–4 · 06-test-report

## 1. 测试范围与环境

04 测试方案，本地 Python 3.13、独立 PostgreSQL 测试库。

## 2. 执行总览

两批共 56 项通过。

## 3. 单元测试（PN-UT）逐条结果

P1-UT-01 tests/test_employee_skills.py::test_package_binding_is_cli_only 三种协议通过。

## 4. 集成测试（PN-IT）逐条结果

P1-IT-01 tests/test_skill_library_api_postgres.py::test_employee_package_options_by_engine 通过，CLI 主机及凭据校验使用测试替身。开发库只读查询 CLI 17、默认 0。

## 5. 通用核对项（PN-CM）逐条结果

P1-CM-01 架构门禁通过。保留租户、业务、工作区联结。

## 6. 回归范围

执行配置、技能契约、包导入、固定版本回归通过。

## 7. 迭代中发现并修复的缺陷

修正测试草稿版本及切换协议的输入。

## 8. 残留风险

未验证真实 CLI 执行。全库 Ruff 有既有 RUF100 和 46 份格式差异。

## 9. CI 证据（可选，非阶段验收门禁）

本地验证。

## 附录 A 本地执行输出快照（YYYY-MM-DD，工作目录 `backend/`）

55 passed + 1 passed，变更的 7 个 Python 文件检查通过。

