> 2026-12-28 | 对照 03-technical-design.md

# 技术设计
以下路径相对于 backend/src/agent_platform。
core_platform/platform_services/i18n.py 解析语言偏好并查找静态译文。监控的 monitoring/routes.py 在响应中翻译清单和通知，将已知历史摘要映射到键。
applications/customer_service 下的 routes.py 和 menu_routes.py 翻译模块和内置菜单。applications/platform_runtime/api/routes.py 和 core_platform/tool_gateway 下的 routes.py、openapi.py 翻译渠道元数据和导入预览的默认文案。
business_capabilities/memory 下的 injection.py 和 service.py 按客服语言渲染固定模板。summary.py 和 extraction.py 复用已发布配置查询取得 reply_language，自动模式参考最近一条客户发言。保留字段词表、输出限制和重试规则。
knowledge/wiki/extractor.py 要求主题保留原文语言。提示词指纹改变后，下次构建可能重新提取。离线解析保持不变。
运维界面按 locale、Accept-Language、简体中文的顺序选择语言。客户语言单独处理。保留监控写入、授权和模型调用流程。无需迁移或调整部署配置，回滚时还原补丁。测试比较不同语言的返回值、记忆指令和受影响功能。
