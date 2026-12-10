# 可用天數與可用工時（負責：B）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

from datetime import date

DEFAULT_WEEKLY_HOURS = 6


def count_available_days(start, deadline, unavailable):
    """計算可用天數（spec 4.2）。
    輸入：start、deadline 日期 str（YYYY-MM-DD）；unavailable 不可用日期 list[str]
    輸出：int
    """
    start_date = date.fromisoformat(start)
    deadline_date = date.fromisoformat(deadline)
    total_days = (deadline_date - start_date).days + 1

    unavailable_dates = set()
    for unavailable_date in unavailable:
        current_date = date.fromisoformat(unavailable_date)
        if start_date <= current_date <= deadline_date:
            unavailable_dates.add(current_date)

    return total_days - len(unavailable_dates)


def calc_capacity(member, start, deadline):
    """計算組員的可用工時 C_i（spec 4.2）。
    輸入：member 組員 dict；start、deadline 日期 str
    輸出：float
    """
    start_date = date.fromisoformat(start)
    deadline_date = date.fromisoformat(deadline)
    joined = member.get("joined")
    if joined is not None:
        joined_date = date.fromisoformat(joined)
        if joined_date > start_date:
            start_date = joined_date

    if start_date > deadline_date:
        return 0

    available_days = count_available_days(
        start_date.isoformat(),
        deadline_date.isoformat(),
        member.get("unavailable_dates", []),
    )
    weekly_hours = member.get("weekly_hours")
    if weekly_hours is None:
        weekly_hours = 0
    return weekly_hours / 7 * available_days


def blank_weekly_hours(members, tasks, start, deadline):
    """算出沒填時數的組員每週以幾小時估算（spec 4.2）：取下面兩者較大的值
    1. 分擔其他人做不完的工時：（有工時任務的總工時 − 已填者的可用工時）÷ 沒填的人數 ÷ 專題天數 × 7，最小 0
    2. 已填者每週時數的平均
    沒有人填時，第 1 項就是全組人均需要的時數。
    輸入：members 組員 list[dict]；tasks 任務 list[dict]；start、deadline 日期 str
    輸出：float；沒有人填、也還沒有任何有工時的任務時為 None（改用預設值）
    """
    active = [member for member in members if member.get("active", True)]
    filled = [member for member in active if member.get("weekly_hours") is not None]
    blank_count = len(active) - len(filled)
    task_hours = sum(task["est_hours"] for task in tasks if task.get("est_hours") is not None)
    days = (date.fromisoformat(deadline) - date.fromisoformat(start)).days + 1

    candidates = []
    if task_hours > 0 and blank_count > 0 and days > 0:
        filled_capacity = sum(calc_capacity(member, start, deadline) for member in filled)
        candidates.append(max(0, task_hours - filled_capacity) / blank_count / days * 7)
    if filled:
        candidates.append(sum(member["weekly_hours"] for member in filled) / len(filled))
    return max(candidates) if candidates else None


def effective_hours(members, tasks, start, deadline):
    """算出每位組員的有效每週時數（spec 4.2）。
    輸入：members 組員 list[dict]；tasks 任務 list[dict]；start、deadline 日期 str
    輸出：dict（組員 id → 有效每週時數）
    """
    # 留空的人分擔已填者做不完的工時，至少是已填者的平均；兩者都沒有時用預設值
    default_hours = blank_weekly_hours(members, tasks, start, deadline)
    if default_hours is None:
        default_hours = DEFAULT_WEEKLY_HOURS

    effective = {}
    for member in members:
        if not member.get("active", True):
            effective[member["id"]] = 0
        elif member.get("weekly_hours") is not None:
            effective[member["id"]] = member["weekly_hours"]
        else:
            effective[member["id"]] = default_hours

    return effective
