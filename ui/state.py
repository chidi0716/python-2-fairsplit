# 共用狀態寫入：update_tasks、修改歷史（返回上一步、取消返回）、重算可用工時（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
import copy

import streamlit as st

from logic.capacity import calc_capacity, effective_hours


# 修改歷史最多保留幾步（只存在這次使用中，重新整理頁面後清空）
HISTORY_LIMIT = 20
# 這些輸入元件第一次出現時才從資料帶入初值（spec 15.5）；返回上一步後要清掉，才會重新讀取還原後的資料
DATA_WIDGET_KEYS = ("app_project_name", "app_start", "app_deadline", "tasks_description",
                    "guide_name", "guide_start", "guide_deadline")
DATA_WIDGET_PREFIXES = ("app_rename_", "availability_hours_", "availability_skills_")


def update_tasks(new_tasks, undo_label=None):
    """寫入任務並讓表格重新讀取（spec 15.2）。所有寫入 tasks 的地方都要透過這個函式。
    輸入：new_tasks 任務 list[dict]；undo_label 這一步在「返回上一步」顯示的名稱 str 或 None（例如「分配」）
    輸出：無（寫入 st.session_state["tasks"]，並把 tasks_version 加 1）
    """
    if undo_label is not None:
        st.session_state["history_label"] = undo_label
    # 存一份新的 list，避免呼叫端之後改到同一個物件
    st.session_state["tasks"] = list(new_tasks)
    # 版本號加 1，data_editor 的 key 跟著改變，表格才會重新讀取 tasks（spec 15.5）
    st.session_state["tasks_version"] = st.session_state.get("tasks_version", 0) + 1


def _snapshot():
    """（內部用）目前的專題、組員與任務，深複製一份，之後的修改不會影響它。"""
    return copy.deepcopy({key: st.session_state[key] for key in ("project", "members", "tasks")})


def _default_label(before, after):
    """（內部用）沒有指定名稱時，依改到哪些資料命名這一步。"""
    parts = []
    if before["tasks"] != after["tasks"]:
        parts.append("任務")
    if before["members"] != after["members"]:
        parts.append("組員與可用時間")
    if before["project"] != after["project"]:
        parts.append("專題設定")
    return "修改" + "、".join(parts)


def track_history():
    """記錄修改歷史：和上次記錄的資料比對，有變動就把變動前的資料放進 history（spec 15.2）。
    app.py 每次執行到最後、存檔前呼叫；不論資料是在哪裡、用什麼方式改的，都會被記到。
    輸入：無
    輸出：無（寫入 history、history_base，清掉 history_label）
    """
    current = _snapshot()
    base = st.session_state.get("history_base")
    if base is None:
        st.session_state["history_base"] = current
        return
    if base == current:
        return
    label = st.session_state.pop("history_label", None) or _default_label(base, current)
    history = st.session_state.setdefault("history", [])
    history.append({"label": label, **base})
    del history[:-HISTORY_LIMIT]
    st.session_state["history_base"] = current
    # 有新的修改後，之前返回掉的步驟就不能再取消返回（和一般軟體的復原、重做相同）
    st.session_state["redo"] = []


def _restore(step):
    """（內部用）把專題、組員與任務換成 step 裡的資料，並清掉會顯示舊值的輸入元件。"""
    st.session_state["project"] = copy.deepcopy(step["project"])
    st.session_state["members"] = copy.deepcopy(step["members"])
    update_tasks(copy.deepcopy(step["tasks"]))
    # 還原後的資料就是新的比對基準，不會被當成另一次修改
    st.session_state["history_base"] = _snapshot()
    st.session_state.pop("history_label", None)
    for key in list(st.session_state.keys()):
        if key in DATA_WIDGET_KEYS or key.startswith(DATA_WIDGET_PREFIXES):
            del st.session_state[key]


def undo_last():
    """返回上一步：把專題、組員與任務還原到最近一次修改之前，可以連續返回；
    返回前的資料放進 redo，之後可以「取消返回」（spec 15.2）。
    輸入：無
    輸出：無（沒有可返回的修改時不做事）
    """
    history = st.session_state.get("history") or []
    if not history:
        return
    step = history.pop()
    st.session_state.setdefault("redo", []).append({"label": step["label"], **_snapshot()})
    _restore(step)


def redo_last():
    """取消返回：重新套用最近一次被「返回上一步」取消的修改，可以連續取消（spec 15.2）。
    輸入：無
    輸出：無（沒有可取消的返回時不做事）
    """
    redo = st.session_state.get("redo") or []
    if not redo:
        return
    step = redo.pop()
    st.session_state.setdefault("history", []).append({"label": step["label"], **_snapshot()})
    _restore(step)


def render_undo_buttons(key):
    """在表格旁畫「返回上一步」與「取消返回」；每個表格各放一組，全部共用同一份歷史（spec 3.1、15.2）。
    輸入：key 這一組按鈕的名稱 str（例如 "tasks"，同一畫面不可重複）
    輸出：同一列左邊的空欄，呼叫端可以在裡面放切換鈕或說明，和按鈕排在同一列
    """
    history = st.session_state.get("history") or []
    redo = st.session_state.get("redo") or []
    left_column, undo_column, redo_column = st.columns([4, 1, 1], vertical_alignment="center")
    undo_column.button(
        "返回上一步", icon=":material/undo:", key=f"{key}_undo", on_click=_undo, disabled=not history,
        help=f"回到「{history[-1]['label']}」之前" if history else None, width="stretch",
    )
    redo_column.button(
        "取消返回", icon=":material/redo:", key=f"{key}_redo", on_click=_redo, disabled=not redo,
        help=f"重新套用「{redo[-1]['label']}」" if redo else None, width="stretch",
    )
    return left_column


def _undo():
    """（內部用，按鈕回呼）返回上一步並提示回到哪一步之前。"""
    history = st.session_state.get("history") or []
    if history:
        label = history[-1]["label"]
        undo_last()
        # 例如「新專題」會打開使用教學，返回後回到原本的畫面
        st.session_state["guide_open"] = False
        st.toast(f"已返回「{label}」之前")


def _redo():
    """（內部用，按鈕回呼）取消返回並提示重新套用了哪一步。"""
    redo = st.session_state.get("redo") or []
    if redo:
        label = redo[-1]["label"]
        redo_last()
        st.toast(f"已重新套用「{label}」")


def set_history_label(label):
    """指定下一個被記錄的修改名稱（例如「新專題」「還原備份」）。
    輸入：label 名稱 str
    輸出：無
    """
    st.session_state["history_label"] = label


def refresh_capacities():
    """依組員與專題期間重算每人的可用工時，寫入 capacities（spec 4.2、15.2）。
    app.py 每次執行時在畫出分頁前呼叫，三個分頁讀到的才都是最新值（spec 15.5）。
    輸入：無（從 st.session_state 讀 members、project）
    輸出：無（有變動才寫入 st.session_state["capacities"]）
    """
    project = st.session_state["project"]
    members = st.session_state["members"]
    # 先補好有效每週時數（沒填的人用估計值），再算整段期間的可用工時（spec 4.2）
    hours = effective_hours(members, st.session_state["tasks"], project["start"], project["deadline"])
    capacities = {}
    for member in members:
        filled = dict(member)
        filled["weekly_hours"] = hours.get(member["id"], 0)
        capacities[member["id"]] = calc_capacity(filled, project["start"], project["deadline"])
    if capacities != st.session_state.get("capacities"):
        st.session_state["capacities"] = capacities
