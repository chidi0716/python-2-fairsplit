# 任務對話與分工意見（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
# v2.0 空殼：先回傳範例值，讓其他人可以先呼叫；由負責人換成真正的程式（spec 16.1）。


# 對話只送最近幾輪（spec 5.3「AI 對話的共同規則」）
MAX_CHAT_ROUNDS = 10


def chat_about_tasks(history, context, tasks, message, attachment_text=""):
    """（v2.0 空殼）依使用者的要求，請 AI 提出修改後的任務清單（spec 5.3）。
    輸入：history 對話紀錄 list；context 專題背景 str（build_chat_context）；tasks 任務 list；
          message 使用者訊息 str；attachment_text 附件文字 str
    輸出：(回覆 str, 新任務 list 或 None)
    """
    return "AI 暫時無法回答", None


def chat_about_assignment(history, context, message, tasks, members):
    """（v2.0 空殼）依分工摘要回答組長的問題，可提出換人建議（spec 5.3、案例 45）。
    輸入：history 對話紀錄 list；context 專題背景 str（build_chat_context）；message 使用者訊息 str；tasks 任務 list；members 組員 list
    輸出：(回覆 str, 換人建議 dict：任務 id → 組員 id)
    """
    return "AI 暫時無法回答", {}
