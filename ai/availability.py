# AI 解析可用時間（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

from datetime import date

from ai.client import call_ai, parse_ai_json
from logic.validators import validate_availability


WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]


def build_availability_prompt(text, start, deadline, today=None):
    """組出可用時間解析的提示詞（spec 5.3）。
    輸入：text 可用時間描述 str；start、deadline 日期 str；today 今天日期 str（沒給用今天，讓 AI 算得出「下週三」）
    輸出：提示詞 str
    """
    today_date = date.fromisoformat(today) if today else date.today()
    return (
        "請用繁體中文回答。\n"
        f"今天是 {today_date.isoformat()}（星期{WEEKDAYS[today_date.weekday()]}），"
        f"專題期間是 {start} 到 {deadline}。\n"
        "請把下面這句話轉成可用時間：每週可投入的總小時數，以及期間內完全不能工作的日期。\n"
        "- 句子沒提到的部分不要自行假設；無法判斷每週小時數時填 null。\n"
        "- 每週固定不能工作的日子（例如「週末要打工」）不要列成日期，"
        "請直接反映在每週小時數裡；只列出特定日期的整天缺席（例如考試、出遊）。\n"
        "- 「下週三」「這個週末」這類說法，請依今天的日期換算成實際日期；連續多天請逐日列出。\n"
        "- 句子用每天的時數描述時（例如「平日每天 1 小時」），請換算成每週總小時數。\n\n"
        "只回傳 JSON，不要任何說明文字，格式如下：\n"
        '{"weekly_hours": 6, "unavailable_dates": ["2026-12-01"]}\n\n'
        f"句子：{text}"
    )


def parse_availability_with_ai(text, start, deadline, today=None):
    """請 AI 把一句話轉成可用時間，回傳前呼叫 validate_availability。
    輸入：text 描述 str；start、deadline 日期 str；today 今天日期 str（沒給用今天）
    輸出：({"weekly_hours": float 或 None, "unavailable_dates": list} 或 None, 提示訊息 list[str])
    """
    fallback_message = "請手動填寫每週可用小時"
    prompt = build_availability_prompt(text, start, deadline, today)
    response, error_kind = call_ai(prompt)
    if not response:
        messages = {
            "no_key": "還沒設定 AI 金鑰，請見 README 的「AI 設定」，或手動填寫每週可用小時",
            "quota": "AI 免費額度暫時用完，請過一分鐘再試，或手動填寫每週可用小時",
            "timeout": "AI 回應太久，請稍後再試，或手動填寫每週可用小時",
            "error": "AI 沒有回應，請手動填寫每週可用小時或稍後再試",
        }
        return None, [messages.get(error_kind, messages["error"])]

    response_data = parse_ai_json(response)
    if not isinstance(response_data, dict):
        return None, ["AI 的回應看不懂，請手動填寫每週可用小時"]

    cleaned_data, messages = validate_availability(response_data, start, deadline)
    if cleaned_data["weekly_hours"] is None:
        if fallback_message not in messages:
            messages.append(fallback_message)
        return cleaned_data, messages

    return cleaned_data, messages
