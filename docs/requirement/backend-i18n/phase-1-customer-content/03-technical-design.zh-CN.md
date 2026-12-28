> 2026-12-28 | 对照 03-technical-design.md

# 技术设计
在 backend/src/agent_platform 下，core_platform/platform_services/i18n.py 解析语言权重。applications/platform_runtime/api/routes.py 和 business_capabilities/evaluation 的 service.py、workbook.py 按 locale 和 Accept-Language 生成模板，按统一字段识别列。重复映射和未知数据列在写入前拒绝。导出保留等号开头的文字。
applications/platform_runtime/api/schemas.py 与 applications/customer_service/customer_routes.py 传递 customer_locale，conversation/service.py 依次参考显式语言、版本化 reply_language、用户文本，兜底中文。knowledge/wiki/synthesis.py 限制 output_language，保留网关和证据验证。
会话和知识库没有独立语言字段。不新增配置或迁移。验证请求、往返和消息写入。合并前评审，回滚时还原代码，保留原表和消息。
