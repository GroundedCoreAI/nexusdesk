"""Messages shared by runtime history, business ledger and outgoing channels."""

from agent_platform.core_platform.platform_services.i18n import customer_language

MESSAGES = {
    "zh-CN": {"close": "会话已关闭。", "reopen": "会话已重新打开。"},
    "zh-TW": {"close": "對話已關閉。", "reopen": "對話已重新開啟。"},
    "en": {"close": "Conversation closed.", "reopen": "Conversation reopened."},
    "hi": {"close": "बातचीत बंद कर दी गई है।", "reopen": "बातचीत फिर से शुरू हो गई है।"},
}


def transition_text(operation: str, language: str | None, text: str) -> str:
    return MESSAGES[customer_language(language, text)][operation]
