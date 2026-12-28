"""Messages shared by runtime history, business ledger and outgoing channels."""

import re

MESSAGES = {
    "zh-CN": {"close": "会话已关闭。", "reopen": "会话已重新打开。"},
    "zh-TW": {"close": "對話已關閉。", "reopen": "對話已重新開啟。"},
    "en": {"close": "Conversation closed.", "reopen": "Conversation reopened."},
    "hi": {"close": "बातचीत बंद कर दी गई है।", "reopen": "बातचीत फिर से शुरू हो गई है।"},
}


def transition_text(operation: str, language: str | None, text: str) -> str:
    """Use script hints only in auto mode. Ambiguous text retains the legacy default."""
    if not language or language == "auto":
        language = "zh-CN"
        if re.search("[一-鿿]", text):
            if re.search("[嗎謝幫請問開關訂單資訊這個還顧對話處臺灣]", text):
                language = "zh-TW"
        elif re.search("[ऀ-ॿ]", text):
            language = "hi"
        elif re.search("[a-zA-Z]{2,}", text):
            language = "en"
    return MESSAGES.get(language, MESSAGES["zh-CN"])[operation]
