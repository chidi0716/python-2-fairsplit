# 分頁 3 上半：分配按鈕與指派表（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
import math

import pandas as pd
import streamlit as st

from logic.capacity import calc_capacity
from logic.planner import assign_tasks
from ui.state import update_tasks

# 狀態：存檔用英文，畫面顯示中文（spec 14）
STATUS_LABELS = {"todo": "未開始", "doing": "進行中", "done": "已完成"}


def render_assign_section():
    """畫出分頁 3 上半：分配按鈕與指派表，並重算 capacities（spec 3.1、15.2）。
    輸入：無（從 st.session_state 讀資料）
    輸出：無
    """
    # 每次執行都重算可用工時，給分頁 3 下半（C）使用（spec 15.2）
    _update_capacities()

    st.subheader("分配")
    tasks = st.session_state["tasks"]
    members = st.session_state["members"]
    if not members or not tasks:
        st.info("請先在左側欄新增組員，並在「任務」分頁新增任務。")
        return

    st.button("分配", type="primary", on_click=_run_assign)
    st.caption("鎖定或已完成的任務不會被重新分配；再按一次「分配」會重分其他任務。")
    # 分配結果的提示訊息，顯示一次後就清掉
    message = st.session_state.pop("assign_message", None)
    if message is not None:
        level, text = message
        if level == "success":
            st.success(text)
        else:
            st.warning(text)

    _render_assign_table(tasks, members)


# ---------- 以下是本檔內部用的小函式 ----------

def _update_capacities():
    """（內部用）依 members 與專題期間重算每人的可用工時，寫入 capacities。
    輸入：無
    輸出：無
    """
    project = st.session_state["project"]
    capacities = {}
    for member in st.session_state["members"]:
        capacities[member["id"]] = calc_capacity(member, project["start"], project["deadline"])
    # 有變動才寫回
    if capacities != st.session_state["capacities"]:
        st.session_state["capacities"] = capacities


def _run_assign():
    """（內部用，按鈕回呼）用貪心法分配，只把結果寫回未鎖定且未完成的任務（spec 4.3）。
    輸入：無
    輸出：無
    """
    tasks = st.session_state["tasks"]
    result = assign_tasks(tasks, st.session_state["capacities"])
    if not result:
        st.session_state["assign_message"] = ("warning", "請先輸入可用時間")
        return

    new_tasks = []
    for task in tasks:
        new_task = dict(task)
        is_fixed = task.get("locked", False) or task.get("status") == "done"
        if not is_fixed and task["id"] in result:
            new_task["assignee"] = result[task["id"]]
        new_tasks.append(new_task)
    update_tasks(new_tasks)
    st.session_state["assign_message"] = ("success", "已依可用工時完成分配。")


def _render_assign_table(tasks, members):
    """（內部用）指派表：可改負責人、鎖定、狀態與實際工時，有變動才寫回。
    輸入：tasks 任務 list[dict]；members 組員 list[dict]
    輸出：無
    """
    name_by_id = {member["id"]: member["name"] for member in members}
    id_by_name = {member["name"]: member["id"] for member in members}
    label_to_status = {label: status for status, label in STATUS_LABELS.items()}

    # 畫面顯示姓名與中文狀態；沒有負責人時顯示空白（spec 15.5）
    rows = []
    for task in tasks:
        rows.append({
            "id": task["id"],
            "title": task["title"],
            "est_hours": task["est_hours"],
            "assignee": name_by_id.get(task.get("assignee"), ""),
            "locked": bool(task.get("locked", False)),
            "status": STATUS_LABELS.get(task.get("status"), "未開始"),
            "actual_hours": task.get("actual_hours"),
        })
    table = pd.DataFrame(rows)

    edited = st.data_editor(
        table,
        column_config={
            "id": None,
            "title": st.column_config.TextColumn("任務名稱"),
            "est_hours": st.column_config.NumberColumn("估計工時", format="%.1f"),
            "assignee": st.column_config.SelectboxColumn(
                "負責人", options=[""] + list(id_by_name)
            ),
            "locked": st.column_config.CheckboxColumn("鎖定"),
            "status": st.column_config.SelectboxColumn(
                "狀態", options=list(label_to_status), required=True
            ),
            "actual_hours": st.column_config.NumberColumn(
                "實際工時（完成後填）", min_value=0.0, max_value=200.0, step=0.5, format="%.1f"
            ),
        },
        disabled=["id", "title", "est_hours"],
        num_rows="fixed",
        hide_index=True,
        key="assign_editor_" + str(st.session_state["tasks_version"]),
    )
    st.caption("手動改負責人時會自動勾選「鎖定」，再按「分配」也不會被改掉；要讓程式重分就取消勾選。")

    new_tasks = []
    for task, row in zip(tasks, edited.to_dict("records")):
        new_task = dict(task)
        new_assignee = id_by_name.get(row["assignee"])
        if new_assignee != task.get("assignee"):
            # 手動指定負責人 = 鎖定（spec 14：locked 表示手動指定）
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


def _clean_hours(value):
    """（內部用）把表格裡的實際工時轉成 float，空白轉成 None。
    輸入：value 表格的值（可能是 None 或 NaN）
    輸出：float 或 None
    """
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    return float(value)
