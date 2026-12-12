# 分頁 3 上半：分配、依組員查看、純文字摘要（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
import math
from datetime import date

import pandas as pd
import streamlit as st

from logic.export import SUMMARY_OPTIONS, format_summary
from logic.planner import assign_tasks
from ui.state import render_undo_buttons, update_tasks

# 狀態：存檔用英文，畫面顯示中文（spec 14）
STATUS_LABELS = {"todo": "未開始", "doing": "進行中", "done": "已完成"}

VIEW_OPTIONS = ["依任務", "依組員"]


def render_assign_section():
    """畫出分頁 3 上半：分配按鈕、過時提示、指派表或依組員查看、純文字摘要（spec 3.1）。
    輸入：無（從 st.session_state 讀資料）
    輸出：無
    """
    st.subheader("分配", anchor="assign-anchor")
    tasks = st.session_state["tasks"]
    members = st.session_state["members"]
    if not members or not tasks:
        st.info("請先在左側欄新增組員，並在「任務」分頁新增任務。")
        return

    _render_buttons(tasks)
    _render_hints(tasks, members)

    if "assign_view" not in st.session_state:
        st.session_state["assign_view"] = VIEW_OPTIONS[0]
    # 檢視方式和「返回上一步」「取消返回」放同一列，按鈕在表格右上方（spec 3.1）
    view_column = render_undo_buttons("assign")
    # 用橫向的單選鈕（各版本都支援），不能取消選取，一定有一個檢視方式
    view = view_column.radio("檢視方式", VIEW_OPTIONS, key="assign_view", horizontal=True,
                             label_visibility="collapsed")
    if view == "依組員":
        _render_by_member(tasks, members)
    else:
        _render_assign_table(tasks, members)

    _render_summary(tasks, members)


# ---------- 以下是本檔內部用的小函式 ----------

def _render_buttons(tasks):
    """（內部用）主按鈕依狀態改變；「全部重新分配」要先確認；可以用表格右上方的「返回上一步」回到分配前。"""
    # 只有固定的任務（例如全員參與每人一份）有負責人時，還算「還沒分配」，主按鈕仍是「分配」
    has_assigned = any(task.get("assignee") and not task.get("locked") for task in tasks)
    columns = st.columns([2, 2, 2, 3])
    if has_assigned:
        columns[0].button("分配未指派的任務", type="primary", on_click=_run_assign, args=(True,),
                          width="stretch")
        columns[1].button("全部重新分配", width="stretch",
                          on_click=lambda: st.session_state.update({"assign_confirm_all": True}))
    else:
        columns[0].button("分配", type="primary", on_click=_run_assign, args=(False,),
                          width="stretch")
        if any(task.get("assignee") for task in tasks):
            columns[1].caption("固定的任務（例如全員參與每人一份）已經有負責人，分配時不會動。")

    if st.session_state.get("assign_confirm_all", False):
        st.warning("全部重新分配會改掉已經公布的分工（固定與已完成的任務不會動），確定嗎？")
        ok_column, cancel_column, _ = st.columns([1, 1, 4])
        ok_column.button("確定重新分配", type="primary", on_click=_run_assign, args=(False,))
        cancel_column.button("取消", on_click=lambda: st.session_state.update({"assign_confirm_all": False}))

    message = st.session_state.pop("assign_message", None)
    if message is not None:
        level, text = message
        (st.success if level == "success" else st.warning)(text)


def _assign_signature():
    """（內部用）會影響分配結果的資料：未完成任務的工時與類型、每人的可用工時與擅長項目。
    和上次分配時不同，就提示「建議重新分配」。"""
    tasks = st.session_state["tasks"]
    task_part = tuple(
        (task["id"], task.get("est_hours"), task.get("category"))
        for task in tasks if task.get("status") != "done"
    )
    capacity_part = tuple(sorted((key, round(value, 1)) for key, value in st.session_state["capacities"].items()))
    skill_part = tuple((member["id"], tuple(member.get("skills", []))) for member in st.session_state["members"])
    return task_part, capacity_part, skill_part


def _run_assign(only_unassigned):
    """（內部用，按鈕回呼）用貪心法分配（spec 4.3），寫回未固定、未完成的任務，可以返回上一步。
    輸入：only_unassigned 只分配沒有負責人的任務 bool
    輸出：無
    """
    st.session_state["assign_confirm_all"] = False
    tasks = st.session_state["tasks"]
    skills = {member["id"]: member.get("skills", []) for member in st.session_state["members"]}
    result = assign_tasks(tasks, st.session_state["capacities"], skills, only_unassigned)
    if not result:
        st.session_state["assign_message"] = ("warning", "請先輸入可用時間：目前沒有人有可用工時。")
        return

    new_tasks = []
    changed = 0
    for task in tasks:
        new_task = dict(task)
        writable = (
            not task.get("locked", False)
            and task.get("status") != "done"
            and task["id"] in result
            and (not only_unassigned or task.get("assignee") is None)
        )
        if writable and result[task["id"]] != task.get("assignee"):
            new_task["assignee"] = result[task["id"]]
            changed += 1
        new_tasks.append(new_task)

    st.session_state["assign_signature"] = _assign_signature()
    if changed == 0:
        st.session_state["assign_message"] = ("success", "沒有需要改變的指派。")
        return
    update_tasks(new_tasks, undo_label="全部重新分配" if not only_unassigned and
                 any(task.get("assignee") for task in tasks) else "分配")
    st.session_state["assign_message"] = ("success", f"已分配 {changed} 個任務")


def _render_hints(tasks, members):
    """（內部用）過時提示、待估任務、負責人沒有可用時間的警告（spec 3.1）。"""
    signature = st.session_state.get("assign_signature")
    if signature is not None and signature != _assign_signature():
        st.info("任務或可用時間在上次分配後有變動，建議重新分配。")

    pending = [task for task in tasks if task.get("est_hours") is None]
    if pending:
        st.info(f"{len(pending)} 個任務還沒有工時，不會分配；到「任務」分頁填工時或用 AI 估計")

    capacities = st.session_state["capacities"]
    name_by_id = {member["id"]: member["name"] for member in members}
    stuck = {}
    for task in tasks:
        assignee = task.get("assignee")
        if assignee and task.get("status") != "done" and capacities.get(assignee, 0) <= 0:
            stuck.setdefault(assignee, []).append(task["title"])
    for member_id, titles in stuck.items():
        st.warning(f"{name_by_id.get(member_id, member_id)}沒有可用時間，請改派：{'、'.join(titles)}")


def _render_assign_table(tasks, members):
    """（內部用）指派表：可改負責人、固定、狀態與實際工時，有變動才寫回（spec 15.5）。"""
    name_by_id = {member["id"]: member["name"] for member in members}
    id_by_name = {member["name"]: member["id"] for member in members}
    label_to_status = {label: status for status, label in STATUS_LABELS.items()}

    # 畫面顯示姓名與中文狀態；沒有負責人時顯示空白（spec 15.5）
    rows = []
    for task in tasks:
        rows.append({
            "id": task["id"],
            "title": task["title"],
            # 空值在 Streamlit 表格會顯示「None」，工時一律轉成文字，空白就是空字串（spec 15.5）
            "est_hours": "" if task.get("est_hours") is None else f"{task['est_hours']:g}",
            "due_date": _short_date(task.get("due_date")),
            "assignee": name_by_id.get(task.get("assignee"), ""),
            "locked": bool(task.get("locked", False)),
            "status": STATUS_LABELS.get(task.get("status"), "未開始"),
            "actual_hours": "" if task.get("actual_hours") is None else f"{task['actual_hours']:g}",
        })

    edited = st.data_editor(
        pd.DataFrame(rows),
        column_config={
            "id": None,
            "title": st.column_config.TextColumn("任務名稱"),
            "est_hours": st.column_config.TextColumn("工時（空白＝待估）"),
            "due_date": st.column_config.TextColumn("截止日"),
            "assignee": st.column_config.SelectboxColumn("負責人", options=[""] + list(id_by_name)),
            "locked": st.column_config.CheckboxColumn("固定"),
            "status": st.column_config.SelectboxColumn("狀態", options=list(label_to_status), required=True),
            "actual_hours": st.column_config.TextColumn(
                "實際工時（完成後填）", help="0–200 小時", validate=r"^\s*(\d+(\.\d*)?)?\s*$"
            ),
        },
        disabled=["id", "title", "est_hours", "due_date"],
        num_rows="fixed",
        hide_index=True,
        key="assign_editor_" + str(st.session_state["tasks_version"]),
    )
    st.caption("手動改負責人會自動勾選「固定」，分配時不會被改掉。任務名稱、工時與截止日到「任務」分頁改。")

    new_tasks = []
    for task, row in zip(tasks, edited.to_dict("records")):
        new_task = dict(task)
        new_assignee = id_by_name.get(row["assignee"])
        if new_assignee != task.get("assignee"):
            # 手動指定負責人 = 固定（spec 14：locked 表示手動指定）
            new_task["assignee"] = new_assignee
            new_task["locked"] = new_assignee is not None
        else:
            new_task["locked"] = bool(row["locked"])
        new_task["status"] = label_to_status.get(row["status"], "todo")
        new_task["actual_hours"] = _clean_hours(row["actual_hours"])
        new_tasks.append(new_task)

    # 有變動才寫回（spec 15.5）
    if new_tasks != tasks:
        update_tasks(new_tasks)
        st.rerun()


def _render_by_member(tasks, members):
    """（內部用）依組員查看：每人一區塊，列出任務、合計工時與任務數；依名單順序，不排名（spec 4.4）。"""
    for member in members:
        own = [task for task in tasks if task.get("assignee") == member["id"]]
        if not own and not member.get("active", True):
            continue
        total = sum(task["est_hours"] for task in own if task.get("est_hours") is not None)
        with st.container(border=True):
            title = f"**{member['name']}**　合計 {total:g} 小時・{len(own)} 個任務"
            if not member.get("active", True):
                title += "　:gray[（不再參與）]"
            st.markdown(title)
            if own:
                st.markdown("\n".join(f"- {_task_line(task)}" for task in own))
            else:
                st.caption("目前沒有分到任務")

    unassigned = [task for task in tasks if not task.get("assignee")]
    if unassigned:
        with st.container(border=True):
            st.markdown(f"**未指派**　{len(unassigned)} 個任務")
            st.markdown("\n".join(f"- {_task_line(task)}" for task in unassigned))


def _task_line(task):
    """（內部用）依組員查看的一行，例如「寫報告　3 小時｜12/10 前｜已完成｜固定」。"""
    parts = ["待估" if task.get("est_hours") is None else f"{task['est_hours']:g} 小時"]
    if task.get("due_date"):
        parts.append(f"{_short_date(task['due_date'])} 前")
    parts.append(STATUS_LABELS.get(task.get("status"), "未開始"))
    if task.get("locked"):
        parts.append("固定")
    return f"{task['title']}　{'｜'.join(parts)}"


def _render_summary(tasks, members):
    """（內部用）分工結果（純文字）：勾選要包含的項目，一鍵複製或下載 .txt（spec 3.1、案例 40）。"""
    # 給固定 key：勾選選項重跑畫面時，收合區塊維持展開（不給時會被當成新的元件而收起）
    with st.expander("分工結果（純文字，可貼到群組）", key="assign_summary_expander"):
        columns = st.columns(len(SUMMARY_OPTIONS))
        options = set()
        for index, option in enumerate(SUMMARY_OPTIONS):
            if columns[index].checkbox(option, key=f"assign_summary_{index}"):
                options.add(option)
        text = format_summary(st.session_state["project"], members, tasks,
                              st.session_state["capacities"], options)
        st.code(text, language=None)
        st.download_button("下載 .txt", data=text, file_name=f"分工結果_{date.today().isoformat()}.txt",
                           mime="text/plain")
        st.caption("右上角的按鈕可以一鍵複製。")


def _short_date(text):
    """（內部用）"2026-12-10" → "12/10"；沒有日期回傳空字串。"""
    if not text:
        return ""
    day = date.fromisoformat(text)
    return f"{day.month}/{day.day}"


def _clean_hours(value):
    """（內部用）把表格裡的實際工時文字轉成 0–200 的 float，空白或看不懂時轉成 None。"""
    if value is None:
        return None
    try:
        hours = float(str(value).strip())
    except ValueError:
        return None
    if math.isnan(hours):
        return None
    return min(200.0, max(0.0, hours))
