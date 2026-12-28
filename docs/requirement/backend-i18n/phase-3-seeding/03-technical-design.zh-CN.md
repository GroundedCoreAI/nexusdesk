> 已规划 | 2026-12-28 | 02 FR-1–3

> 2026-12-28 修订。test_local_skill_store 遇到 WinError 32 后，调整 core_platform/platform_services/storage/objects.py，在链接和删除临时资源包前关闭文件，保留排他链接和摘要检查。

# 实现方案
## backend/src/agent_platform 下的组件
|区域|改动|
|---|---|
|applications/quickstart_assistants.py 和 resource_loader/importer.py|规范化初始化语言，在限定范围内通过创建记录或已审核别名识别资源，保留重复启动时的锁。|
|business_capabilities 下的 conversation、human_handoff、customer_service、memory|共享客户语言判断，工单名称通过 SQL 参数绑定，仅翻译固定模板。|
|core_platform/platform_services/model_gateway 和 business_capabilities/open_platform/enterprise_routes.py|按语言选择演示和登录文案，保留工具权限与回调安全检查。|
|仓库根目录下的 scripts/check_backend_i18n.py 和 .github/workflows/ci.yml|执行 AST 与 JSON 校验，按明确记录的字符串检查例外。|
## 数据、配置和回滚
沿用 AGENT_SEED_LOCALE，无需迁移。保留旧名称、租户隔离及显式配置。回滚时还原代码。验证首次及重复初始化、消息、翻译覆盖和 CI 失败场景。
