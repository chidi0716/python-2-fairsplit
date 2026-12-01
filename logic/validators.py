# 可用時間與日期的驗證（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

from datetime import date
import re


def _parse_hours(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        match = re.search(r"\d+(?:\.\d+)?", value)
        if match:
            return float(match.group())
    return None


def _parse_unavailable_date(value, start_date, deadline_date):
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value and start_date <= parsed <= deadline_date:
            return parsed
        return None
    except ValueError:
        pass

    match = re.fullmatch(r"\s*(\d{1,2})[/-](\d{1,2})\s*", value)
    if not match:
        return None
    month, day = (int(part) for part in match.groups())
    candidate_dates = []
    for year in {start_date.year, deadline_date.year}:
        try:
            candidate = date(year, month, day)
        except ValueError:
            continue
        if start_date <= candidate <= deadline_date:
            candidate_dates.append(candidate)
    return min(candidate_dates) if candidate_dates else None


def validate_availability(data, start, deadline):
    """驗證 AI 回傳的可用時間（spec 5.4）。
    輸入：data AI 回傳的 dict；start、deadline 日期 str
    輸出：(清理後的 dict, 提示訊息 list[str])
    """
    cleaned = {"weekly_hours": None, "unavailable_dates": []}
    messages = []

    if not isinstance(data, dict):
        return cleaned, ["請手動填寫每週可用小時"]

    weekly_hours = _parse_hours(data.get("weekly_hours"))
    if weekly_hours is None or weekly_hours < 0:
        messages.append("請手動填寫每週可用小時")
    elif weekly_hours > 60:
        cleaned["weekly_hours"] = 60.0
        messages.append("每週超過 60 小時，已改為 60")
    else:
        cleaned["weekly_hours"] = weekly_hours

    unavailable_dates = data.get("unavailable_dates")
    if not isinstance(unavailable_dates, list):
        unavailable_dates = []
        messages.append("不可用日期格式錯誤，已略過")

    try:
        start_date = date.fromisoformat(start)
        deadline_date = date.fromisoformat(deadline)
    except (TypeError, ValueError):
        messages.append("專題日期格式錯誤，無法驗證不可用日期")
        return cleaned, messages

    invalid_date_found = False
    for unavailable_date in unavailable_dates:
        parsed_date = _parse_unavailable_date(
            unavailable_date,
            start_date,
            deadline_date,
        )
        if parsed_date is None:
            invalid_date_found = True
            continue
        iso_date = parsed_date.isoformat()
        if iso_date not in cleaned["unavailable_dates"]:
            cleaned["unavailable_dates"].append(iso_date)

    if invalid_date_found:
        messages.append("不合法或超出期間的不可用日期已略過")

    return cleaned, messages
