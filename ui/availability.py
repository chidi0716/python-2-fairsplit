# 分頁 2「可用時間」（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
from datetime import date, timedelta

import streamlit as st

from ai.availability import parse_availability_with_ai
from logic.capacity import calc_capacity

WEEKDAY_NAMES = ["一", "二", "三", "四", "五", "六", "日"]


def render_availability_tab():
    """畫出分頁 2：每位組員的可用時間輸入與 AI 解析（spec 3.1）。
    輸入：無（從 st.session_state 讀資料）
    輸出：無
    """
    st.subheader("可用時間")
    members = st.session_state["members"]
    project = st.session_state["project"]
    if not members:
        st.info("請先在左側欄新增組員。")
        return

    st.caption("每人填每週可用小時與不能工作的日期，按「確認」才會寫入。不用寫原因。")
    period_dates = _project_dates(project["start"], project["deadline"])
    ai_enabled = st.session_state["settings"].get("ai_enabled", False)

    for member in members:
        with st.container(border=True):
            _render_member_row(member, project, period_dates, ai_enabled)


# ---------- 以下是本檔內部用的小函式 ----------

def _project_dates(start, deadline):
    """（內部用）列出專題期間內的每一天。
    輸入：start、deadline 日期 str
    輸出：日期 str list，例如 ["2026-11-23", "2026-11-24", ...]
    """
    start_date = date.fromisoformat(start)
    deadline_date = date.fromisoformat(deadline)
    dates = []
    current = start_date
    while current <= deadline_date:
        dates.append(current.isoformat())
        current += timedelta(days=1)
    return dates


def _format_date(text):
    """（內部用）把 "2026-12-01" 顯示成 "12/01（二）"。
    輸入：text 日期 str
    輸出：顯示用 str
    """
    day = date.fromisoformat(text)
    return f"{day.month:02d}/{day.day:02d}（{WEEKDAY_NAMES[day.weekday()]}）"


def _render_member_row(member, project, period_dates, ai_enabled):
    """（內部用）畫出一位組員的輸入區：一句話描述、AI 解析、每週小時、不可用日期、可用工時、確認。
    輸入：member 組員 dict；project 專題 dict；period_dates 專題期間的日期 list；ai_enabled bool
    輸出：無
    """
    member_id = member["id"]
    hours_key = "availability_hours_" + member_id
    dates_key = "availability_dates_" + member_id
    text_key = "availability_text_" + member_id
    messages_key = "availability_messages_" + member_id
    filled_key = "availability_filled_" + member_id

    # 輸入元件第一次出現時才從 members 帶入初值（spec 15.5）
    if hours_key not in st.session_state:
        st.session_state[hours_key] = float(member["weekly_hours"])
    if dates_key not in st.session_state:
        st.session_state[dates_key] = list(member["unavailable_dates"])
    # 專題日期改過時，拿掉已經不在期間內的日期，避免 multiselect 出錯
    st.session_state[dates_key] = [d for d in st.session_state[dates_key] if d in period_dates]

    st.markdown(f"**{member['name']}**")

    # 一句話描述：只送 AI 解析，不存檔（spec 3.1）
    text_column, button_column = st.columns([4, 1], vertical_alignment="bottom")
    text_column.text_input(
        "一句話描述（選填，不用寫原因）",
        key=text_key,
        placeholder="例如：週三週五晚上各 3 小時，12/1 要考試",
    )
    button_column.button(
        "AI 解析",
        key="availability_ai_" + member_id,
        disabled=not ai_enabled,
        on_click=_parse_with_ai,
        args=(member_id, project),
    )
    # AI 解析的提示訊息，顯示一次後就清掉：問題用黃色，成功填入用藍色
    for message in st.session_state.pop(messages_key, []):
        st.warning(message)
    if st.session_state.pop(filled_key, False):
        st.info("AI 已填入下方欄位，請檢查後按「確認」。")

    hours_column, dates_column = st.columns([1, 3])
    hours = hours_column.number_input(
        "每週可用小時", min_value=0.0, max_value=60.0, step=0.5, format="%.1f", key=hours_key
    )
    unavailable_dates = dates_column.multiselect(
        "不能工作的日期", options=period_dates, format_func=_format_date,
        placeholder="沒有就留空", key=dates_key
    )

    # 用畫面上目前的數字預覽可用工時（spec 4.2），四捨五入到小數 1 位
    preview = {"weekly_hours": hours, "unavailable_dates": unavailable_dates}
    capacity = calc_capacity(preview, project["start"], project["deadline"])
    info_column, confirm_column = st.columns([4, 1], vertical_alignment="center")
    info_column.write(f"專題期間可用工時：約 {capacity:.1f} 小時")

    changed = (
        hours != member["weekly_hours"]
        or sorted(unavailable_dates) != sorted(member["unavailable_dates"])
    )
    if changed:
        info_column.caption("尚未確認，按「確認」後才會寫入。")
    confirm_column.button(
        "確認",
        key="availability_confirm_" + member_id,
        type="primary" if changed else "secondary",
        on_click=_confirm_member,
        args=(member_id,),
    )


def _parse_with_ai(member_id, project):
    """（內部用，按鈕回呼）呼叫 AI 解析一句話，把結果填進輸入框，按「確認」後才寫入。
    輸入：member_id 組員 id str；project 專題 dict
    輸出：無
    """
    text = st.session_state.get("availability_text_" + member_id, "").strip()
    messages_key = "availability_messages_" + member_id
    if not text:
        st.session_state[messages_key] = ["請先輸入一句話描述"]
        return

    names = [member["name"] for member in st.session_state["members"]]
    result, messages = parse_availability_with_ai(
        text, names, project["start"], project["deadline"]
    )
    if result is not None:
        # 在回呼裡改寫輸入元件的 key，畫面才會顯示 AI 的結果（spec 15.5）
        if result["weekly_hours"] is not None:
            st.session_state["availability_hours_" + member_id] = float(result["weekly_hours"])
        st.session_state["availability_dates_" + member_id] = list(result["unavailable_dates"])
        st.session_state["availability_filled_" + member_id] = True
    st.session_state[messages_key] = messages


def _confirm_member(member_id):
    """（內部用，按鈕回呼）把畫面上的每週小時與不可用日期寫回 members。
    輸入：member_id 組員 id str
    輸出：無
    """
    hours = st.session_state["availability_hours_" + member_id]
    unavailable_dates = sorted(st.session_state["availability_dates_" + member_id])
    new_members = []
    for member in st.session_state["members"]:
        new_member = dict(member)
        if new_member["id"] == member_id:
            new_member["weekly_hours"] = hours
            new_member["unavailable_dates"] = unavailable_dates
        new_members.append(new_member)
    st.session_state["members"] = new_members
