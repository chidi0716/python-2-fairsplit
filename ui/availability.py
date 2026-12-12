# 分頁 2「可用時間」（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
from datetime import date, timedelta

import streamlit as st

from ai.availability import parse_availability_with_ai
from logic.capacity import blank_weekly_hours, effective_hours
from logic.members import remove_member
from logic.task_ops import CATEGORIES, add_all_member_copies
from ui.state import render_undo_buttons, update_tasks

WEEKDAY_NAMES = ["一", "二", "三", "四", "五", "六", "日"]

# 每週超過這個時數時提醒檢查有沒有填錯（spec 3.1）
HOURS_WARNING = 40


def render_availability_tab():
    """畫出分頁 2：最上方總覽，每位組員一張卡片，修改即存檔（spec 3.1）。
    輸入：無（從 st.session_state 讀資料）
    輸出：無
    """
    st.subheader("可用時間")
    members = st.session_state["members"]
    if not members:
        st.info("請先在左側欄新增組員。")
        return

    _render_overview()
    # 「返回上一步」「取消返回」放在卡片右上方（spec 3.1）
    render_undo_buttons("availability")

    project = st.session_state["project"]
    tasks = st.session_state["tasks"]
    hours_by_id = effective_hours(members, tasks, project["start"], project["deadline"])
    # 留空的人的估算來源（spec 4.2）：預設值、有填者的平均，或分擔其他人做不完的工時
    blank_hours = blank_weekly_hours(members, tasks, project["start"], project["deadline"])
    filled = [m["weekly_hours"] for m in members if m.get("active", True) and m.get("weekly_hours") is not None]
    source = ("預設值" if blank_hours is None else "全組人均需要的時數" if not filled
              else "有填者的平均" if blank_hours == sum(filled) / len(filled) else "分擔其他人做不完的工時")
    # 每兩人一列：同一列的卡片頂端對齊，畫面順序也和組員名單一致
    for row_start in range(0, len(members), 2):
        columns = st.columns(2)
        for column, member in zip(columns, members[row_start : row_start + 2]):
            with column.container(border=True):
                _render_member_card(member, hours_by_id.get(member["id"], 0), source)


# ---------- 以下是本檔內部用的小函式 ----------

def _render_overview():
    """（內部用）最上方總覽：任務總工時、大家的可用工時、還差多少、平均每人每週約需幾小時（spec 3.1）。"""
    project = st.session_state["project"]
    tasks = st.session_state["tasks"]
    members = st.session_state["members"]
    capacities = st.session_state["capacities"]

    task_hours = sum(task["est_hours"] for task in tasks if task.get("est_hours") is not None)
    pending = sum(1 for task in tasks if task.get("est_hours") is None)
    total_capacity = sum(capacities.values())
    people = sum(1 for capacity in capacities.values() if capacity > 0)
    days = (date.fromisoformat(project["deadline"]) - date.fromisoformat(project["start"])).days + 1
    estimated = [m["name"] for m in members if m.get("active", True) and m.get("weekly_hours") is None]

    if not tasks:
        st.info(f"還沒有任務；大家可用 {total_capacity:.1f} 小時。先到「任務」分頁列出要做的事。")
        return

    text = f"任務共 {task_hours:g} 小時"
    if pending:
        text += f"（另有 {pending} 個待估）"
    # 全組都沒填時，估計值是從任務工時倒推的，一定剛好「夠」，不判斷夠不夠（spec 3.1）
    nobody_filled = all(m.get("weekly_hours") is None for m in members if m.get("active", True))
    short = task_hours - total_capacity
    if not nobody_filled:
        text += f"；整個專題期間大家可用 {total_capacity:.1f} 小時，" + (f"還差 {short:.1f} 小時" if short > 0 else "時間足夠")
    if people > 0:
        weekly_need = task_hours / people / days * 7
        text += f"；平均每人每週約需 {weekly_need:.1f} 小時"
    if nobody_filled:
        st.info(text + "。大家還沒填可用時間，填完才能判斷時間夠不夠。")
        return
    if estimated:
        text += f"（{'、'.join(estimated)}的時數是估計值）"
    if short > 0:
        st.warning(text)
    else:
        st.info(text)


def _render_member_card(member, effective, source):
    """（內部用）一位組員的卡片：每週小時、擅長項目、可用工時，進階區有請假、AI 解析與不參與。
    輸入：member 組員 dict；effective 有效每週時數 float；source 留空時的估算來源 str
    輸出：無
    """
    member_id = member["id"]
    if not member.get("active", True):
        st.markdown(f"**{member['name']}** :gray[（這段期間不參與）]")
        st.button("恢復參與", key="availability_activate_" + member_id,
                  on_click=_set_active, args=(member_id, True))
        return

    st.markdown(f"**{member['name']}**")
    hours_key = "availability_hours_" + member_id
    skills_key = "availability_skills_" + member_id
    # 輸入元件第一次出現時才從 members 帶入初值（spec 15.5）
    if hours_key not in st.session_state:
        st.session_state[hours_key] = member.get("weekly_hours")
    if skills_key not in st.session_state:
        st.session_state[skills_key] = list(member.get("skills", []))

    hours_column, skills_column = st.columns([1, 2])
    hours = hours_column.number_input(
        # value=None 才能清空：沒給時 Streamlit 會把空白變回最小值 0（初值由上面的 session_state 帶入）
        "每週可用小時", value=None, min_value=0.0, max_value=60.0, step=0.5, format="%.1f",
        key=hours_key, placeholder="留空",
        on_change=_save_field, args=(member_id, "weekly_hours", hours_key),
    )
    skills_column.multiselect(
        "擅長項目", options=CATEGORIES, key=skills_key, placeholder="沒有就留空",
        on_change=_save_field, args=(member_id, "skills", skills_key),
    )

    capacity = st.session_state["capacities"].get(member_id, 0)
    if hours is None:
        st.caption(f"以 {round(effective, 1):g} 小時估算（{source}）・期間可用約 {capacity:.1f} 小時")
    else:
        st.caption(f"專題期間可用約 {capacity:.1f} 小時")
    if hours is not None and hours > HOURS_WARNING:
        st.warning(f"每週超過 {HOURS_WARNING} 小時，請確認有沒有填錯")

    with st.expander("進階：請假、一句話描述、不參與", key="availability_advanced_" + member["id"]):
        _render_leave(member)
        st.divider()
        _render_ai_parse(member)
        st.divider()
        _render_inactive(member)


def _save_field(member_id, field, key):
    """（內部用，元件的 on_change 回呼）把畫面上的值寫回 members，立即存檔（spec 3.1）。
    輸入：member_id 組員 id；field 欄位名稱 str；key 元件的 key str
    輸出：無
    """
    value = st.session_state[key]
    if field == "skills":
        value = list(value)
    _update_member(member_id, {field: value})


def _update_member(member_id, changes):
    """（內部用）修改一位組員的欄位並顯示已儲存。
    輸入：member_id 組員 id；changes 要改的欄位 dict
    輸出：無
    """
    name = ""
    new_members = []
    for member in st.session_state["members"]:
        if member["id"] == member_id:
            member = {**member, **changes}
            name = member["name"]
        new_members.append(member)
    st.session_state["members"] = new_members
    st.session_state["history_label"] = f"修改{name}的可用時間"
    st.toast(f"已儲存{name}的可用時間")


def _project_dates():
    """（內部用）專題期間的起訖日 (date, date)。"""
    project = st.session_state["project"]
    return date.fromisoformat(project["start"]), date.fromisoformat(project["deadline"])


def _render_leave(member):
    """（內部用）請假日期：選一段期間加入，可加入多段；已加入的依連續日期分段顯示，可移除。"""
    member_id = member["id"]
    start, deadline = _project_dates()
    st.markdown("**請假日期**（整天沒空的日子；每週固定沒空的直接算進每週小時）")

    for first, last in _group_dates(member.get("unavailable_dates", [])):
        text_column, remove_column = st.columns([3, 1], vertical_alignment="center")
        label = _format_date(first) if first == last else f"{_format_date(first)}～{_format_date(last)}"
        text_column.write(label)
        remove_column.button("移除", key=f"availability_leave_remove_{member_id}_{first}",
                             on_click=_remove_leave, args=(member_id, first, last))

    range_key = "availability_leave_" + member_id
    # 選了日期還沒按「加入」就改了專題期間時，選取的日期可能落在期間外，元件會出錯，先清掉
    selected = st.session_state.get(range_key) or ()
    if isinstance(selected, date):
        selected = (selected,)
    if range_key not in st.session_state or any(day < start or day > deadline for day in selected):
        st.session_state[range_key] = ()
    range_column, add_column = st.columns([3, 1], vertical_alignment="bottom")
    range_column.date_input("選擇日期或一段期間", key=range_key, min_value=start, max_value=deadline)
    add_column.button("加入", key="availability_leave_add_" + member_id,
                      on_click=_add_leave, args=(member_id,))


def _group_dates(dates):
    """（內部用）把日期 list 分成連續的段落，例如 [12/1, 12/2, 12/5] → [(12/1, 12/2), (12/5, 12/5)]。"""
    days = sorted(date.fromisoformat(text) for text in dates)
    groups = []
    for day in days:
        if groups and day - groups[-1][1] == timedelta(days=1):
            groups[-1][1] = day
        else:
            groups.append([day, day])
    return [(first.isoformat(), last.isoformat()) for first, last in groups]


def _format_date(text):
    """（內部用）"2026-12-01" → "12/1（二）"。"""
    day = date.fromisoformat(text)
    return f"{day.month}/{day.day}（{WEEKDAY_NAMES[day.weekday()]}）"


def _dates_between(first, last):
    """（內部用）first 到 last（含兩端）的每一天，日期 str list。"""
    days = []
    current = first
    while current <= last:
        days.append(current.isoformat())
        current += timedelta(days=1)
    return days


def _add_leave(member_id):
    """（內部用，按鈕回呼）把選好的日期或期間加入請假日期。"""
    range_key = "availability_leave_" + member_id
    selected = st.session_state.get(range_key) or ()
    if isinstance(selected, date):
        selected = (selected,)
    if not selected:
        st.toast("請先選擇日期")
        return
    first, last = selected[0], selected[-1]
    member = next(member for member in st.session_state["members"] if member["id"] == member_id)
    dates = sorted(set(member.get("unavailable_dates", [])) | set(_dates_between(first, last)))
    _update_member(member_id, {"unavailable_dates": dates})
    st.session_state[range_key] = ()


def _remove_leave(member_id, first, last):
    """（內部用，按鈕回呼）移除一段請假日期。"""
    removed = set(_dates_between(date.fromisoformat(first), date.fromisoformat(last)))
    member = next(member for member in st.session_state["members"] if member["id"] == member_id)
    dates = [day for day in member.get("unavailable_dates", []) if day not in removed]
    _update_member(member_id, {"unavailable_dates": dates})


def _render_ai_parse(member):
    """（內部用）一句話描述 → AI 解析 → 顯示結果 → 按「套用」才寫入（設計原則 3）。"""
    member_id = member["id"]
    ai_enabled = st.session_state["settings"].get("ai_enabled", False)
    running_key = "availability_ai_running_" + member_id
    running = st.session_state.get(running_key, False)

    st.markdown("**一句話描述**（AI 換成每週小時與請假日期）")
    text_column, button_column = st.columns([3, 1], vertical_alignment="bottom")
    text_column.text_input(
        "一句話描述", key="availability_text_" + member_id, label_visibility="collapsed",
        placeholder="例如：週三週五晚上各 3 小時，12/1 要考試",
    )
    button_column.button(
        "AI 解析", key="availability_ai_" + member_id, disabled=not ai_enabled or running,
        on_click=lambda: st.session_state.update({running_key: True}),
    )
    if not ai_enabled:
        st.caption("AI 功能已關閉")

    # 按下後的這次執行才呼叫 AI；按鈕已經畫成停用，處理中連按不會送出兩次（spec 3.1）
    if running:
        with st.spinner("AI 處理中…"):
            _call_ai(member_id)
        st.session_state[running_key] = False
        # 按鈕在處理中時已經畫成停用，重跑一次才會恢復可按
        st.rerun()

    result_key = "availability_ai_result_" + member_id
    pending = st.session_state.get(result_key)
    if not pending:
        return
    result, messages = pending
    for message in messages:
        st.warning(message)
    if result is None:
        return
    parts = []
    if result.get("weekly_hours") is not None:
        parts.append(f"每週 {result['weekly_hours']:g} 小時")
    if result.get("unavailable_dates"):
        parts.append("請假 " + "、".join(_format_date(day) for day in result["unavailable_dates"]))
    if not parts:
        st.warning("AI 沒有從這句話找到每週小時或請假日期，請直接填上方欄位。")
        return
    st.info("AI 解析結果：" + "；".join(parts))
    apply_column, discard_column = st.columns(2)
    apply_column.button("套用", key="availability_ai_apply_" + member_id, type="primary",
                        on_click=_apply_ai_result, args=(member_id,))
    discard_column.button("不要", key="availability_ai_discard_" + member_id,
                          on_click=lambda: st.session_state.pop(result_key, None))


def _call_ai(member_id):
    """（內部用）呼叫 D 的 parse_availability_with_ai，把結果暫存起來等使用者決定。"""
    text = st.session_state.get("availability_text_" + member_id, "").strip()
    result_key = "availability_ai_result_" + member_id
    if not text:
        st.session_state[result_key] = (None, ["請先輸入一句話描述"])
        return
    project = st.session_state["project"]
    result, messages = parse_availability_with_ai(text, project["start"], project["deadline"])
    st.session_state[result_key] = (result, messages)


def _apply_ai_result(member_id):
    """（內部用，按鈕回呼）套用 AI 解析的每週小時與請假日期。"""
    result, _ = st.session_state.pop("availability_ai_result_" + member_id, (None, []))
    if result is None:
        return
    member = next(member for member in st.session_state["members"] if member["id"] == member_id)
    changes = {}
    if result.get("weekly_hours") is not None:
        changes["weekly_hours"] = float(result["weekly_hours"])
        # 在回呼裡改寫輸入元件的 key，畫面才會顯示新的數字（spec 15.5）
        st.session_state["availability_hours_" + member_id] = changes["weekly_hours"]
    if result.get("unavailable_dates"):
        changes["unavailable_dates"] = sorted(
            set(member.get("unavailable_dates", [])) | set(result["unavailable_dates"])
        )
    if changes:
        _update_member(member_id, changes)


def _render_inactive(member):
    """（內部用）「這段期間不參與」：先列出會改為未指派的任務，確認後才寫入（spec 3.1）。"""
    member_id = member["id"]
    confirm_key = "availability_confirm_inactive_" + member_id
    unfinished = [
        task for task in st.session_state["tasks"]
        if task.get("assignee") == member_id and task.get("status") != "done"
    ]
    if not st.session_state.get(confirm_key, False):
        st.button("這段期間不參與", key="availability_inactive_" + member_id,
                  on_click=lambda: st.session_state.update({confirm_key: True}))
        return

    if unfinished:
        titles = "、".join(task["title"] for task in unfinished)
        st.warning(f"{member['name']}負責的未完成任務會改為未指派：{titles}。確定嗎？")
    else:
        st.warning(f"確定{member['name']}這段期間不參與嗎？可用工時會變成 0。")
    confirm_column, cancel_column = st.columns(2)
    confirm_column.button("確定", key="availability_inactive_ok_" + member_id, type="primary",
                          on_click=_set_active, args=(member_id, False))
    cancel_column.button("取消", key="availability_inactive_cancel_" + member_id,
                         on_click=lambda: st.session_state.update({confirm_key: False}))


def _set_active(member_id, active):
    """（內部用，按鈕回呼）設定是否參與；改成不參與時，未完成任務的處理與 remove_member 相同；恢復參與時補上全員任務。"""
    st.session_state["availability_confirm_inactive_" + member_id] = False
    _update_member(member_id, {"active": active})
    # 恢復參與時補上全員任務；不參與時他那份全員任務刪除、其他未完成任務改為未指派（spec 4.6）
    if active:
        new_tasks = add_all_member_copies(st.session_state["tasks"], member_id)
    else:
        new_tasks = remove_member(st.session_state["members"], st.session_state["tasks"], member_id)[1]
    if new_tasks != st.session_state["tasks"]:
        update_tasks(new_tasks)
