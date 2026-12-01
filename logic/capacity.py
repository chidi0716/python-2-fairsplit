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


def effective_hours(members):
    """算出每位組員的有效每週時數（spec 4.2）。
    輸入：members 組員 list[dict]
    輸出：dict（組員 id → 有效每週時數）
    """
    filled_active_hours = [
        member["weekly_hours"]
        for member in members
        if member.get("active", True) and member.get("weekly_hours") is not None
    ]

    if filled_active_hours:
        default_hours = sum(filled_active_hours) / len(filled_active_hours)
    else:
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
