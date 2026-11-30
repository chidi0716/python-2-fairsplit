# 共用狀態寫入：update_tasks、復原、重算可用工時（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
import streamlit as st

from logic.capacity import calc_capacity, effective_hours


def update_tasks(new_tasks, undo_label=None):
    """寫入任務並讓表格重新讀取（spec 15.2）。所有寫入 tasks 的地方都要透過這個函式。
    輸入：new_tasks 任務 list[dict]；undo_label 可以復原時的動作名稱 str 或 None（例如「分配」）
    輸出：無（寫入 st.session_state["tasks"]，並把 tasks_version 加 1）
    """
    # 有動作名稱時，先記下寫入前的任務，讓「復原上一步」可以回去（只保留最近一次）；
    # 一般手動修改沒有動作名稱，清掉復原紀錄，避免之後按復原時把這次的修改也吃掉（spec 15.2）
    if undo_label is not None:
        st.session_state["undo"] = {"label": undo_label, "tasks": list(st.session_state.get("tasks", []))}
    else:
        st.session_state["undo"] = None
    # 存一份新的 list，避免呼叫端之後改到同一個物件
    st.session_state["tasks"] = list(new_tasks)
    # 版本號加 1，data_editor 的 key 跟著改變，表格才會重新讀取 tasks（spec 15.5）
    st.session_state["tasks_version"] = st.session_state.get("tasks_version", 0) + 1


def undo_last():
    """把任務還原到最近一次可復原動作之前（spec 15.2）。
    輸入：無
    輸出：無（沒有可復原的動作時不做事）
    """
    undo = st.session_state.get("undo")
    if not undo:
        return
    update_tasks(undo["tasks"])
    st.session_state["undo"] = None


def refresh_capacities():
    """依組員與專題期間重算每人的可用工時，寫入 capacities（spec 4.2、15.2）。
    app.py 每次執行時在畫出分頁前呼叫，三個分頁讀到的才都是最新值（spec 15.5）。
    輸入：無（從 st.session_state 讀 members、project）
    輸出：無（有變動才寫入 st.session_state["capacities"]）
    """
    project = st.session_state["project"]
    members = st.session_state["members"]
    # 先補好有效每週時數（沒填的人用大家的平均），再算整段期間的可用工時（spec 4.2）
    hours = effective_hours(members)
    capacities = {}
    for member in members:
        filled = dict(member)
        filled["weekly_hours"] = hours.get(member["id"], 0)
        capacities[member["id"]] = calc_capacity(filled, project["start"], project["deadline"])
    if capacities != st.session_state.get("capacities"):
        st.session_state["capacities"] = capacities
