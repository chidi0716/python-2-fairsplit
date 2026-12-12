# 使用教學（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
from datetime import date

import streamlit as st

from logic.members import next_member_id, parse_member_names


def render_guide():
    """第一次使用（沒有組員）時，在主畫面顯示三步驟引導；側欄「使用教學」可重開（spec 3.1）。
    輸入：無（從 st.session_state 讀資料）
    輸出：bool；有顯示引導時回傳 True，app.py 先存檔再停止畫出其他內容，讓使用者專心完成設定
    """
    settings = st.session_state["settings"]
    first_time = not st.session_state["members"] and not settings.get("tutorial_seen", False)
    reopened = st.session_state.get("guide_open", False)
    if not first_time and not reopened:
        return False

    project = st.session_state["project"]
    # 輸入元件第一次出現時才從 project 帶入初值（spec 15.5）
    if "guide_name" not in st.session_state:
        st.session_state["guide_name"] = project["name"]
    if "guide_start" not in st.session_state:
        st.session_state["guide_start"] = date.fromisoformat(project["start"])
    if "guide_deadline" not in st.session_state:
        st.session_state["guide_deadline"] = date.fromisoformat(project["deadline"])

    with st.container(border=True):
        st.subheader("使用教學")

        st.markdown(":material/event: **專題名稱與期間**")
        st.text_input("專題名稱", key="guide_name", placeholder="例如：期末報告")
        start_column, deadline_column = st.columns(2)
        start_column.date_input("起始日（開始分工的那天）", key="guide_start")
        deadline_column.date_input("截止日（最後交件日）", key="guide_deadline")

        st.markdown(":material/group_add: **一次貼上全組姓名**")
        existing = [member["name"] for member in st.session_state["members"]]
        if existing:
            st.caption("目前的組員：" + "、".join(existing) + "；下面只需要填要新增的人。")
        st.text_area(
            "全組姓名（逗號、頓號或換行分隔）",
            key="guide_names",
            placeholder="小明、小華、小美、阿杰",
            height=80,
        )

        st.markdown(":material/tab: **三個分頁怎麼用**")
        st.markdown(
            "1. **任務**：輸入專題描述（可附上課程公告、截圖），按「AI 拆任務」，再逐項修改。\n"
            "2. **可用時間**：填每人每週大概有空幾小時與擅長項目；不知道的人留空，會以有填者的平均估算（其他人時間不夠時，改成分擔做不完的工時）；沒填的人不判斷是否超過可用時間。\n"
            "3. **分配與指標**：按「分配」，看每人的負載率；不滿意可以手動改負責人並「固定」，"
            "最後把分工結果複製貼到群組。專題進行中回來更新進度，有人請假時會建議最少變動的調整。"
        )
        message = st.session_state.pop("guide_message", None)
        if message:
            st.warning(message)

        finish_column, skip_column = st.columns([1, 1])
        finish_column.button("完成，開始使用", type="primary", on_click=_finish, width="stretch")
        skip_column.button("略過", on_click=_close, width="stretch")

    return True


def open_guide():
    """（按鈕回呼）重新打開使用教學；側欄「使用教學」與「新專題」使用（spec 3.1）。
    輸入：無
    輸出：無
    """
    st.session_state["guide_open"] = True


# ---------- 以下是本檔內部用的小函式 ----------

def _finish():
    """（內部用，按鈕回呼）把引導裡填的專題資料與組員寫入，然後關閉引導。
    輸入：無
    輸出：無；日期不合法時留在引導並提示
    """
    start = st.session_state["guide_start"]
    deadline = st.session_state["guide_deadline"]
    if start > deadline:
        st.session_state["guide_message"] = "起始日不可晚於截止日"
        return

    project = dict(st.session_state["project"])
    project["name"] = st.session_state["guide_name"].strip()
    project["start"] = start.isoformat()
    project["deadline"] = deadline.isoformat()
    st.session_state["project"] = project
    # 側欄的輸入框也要一起改，否則側欄會用舊值把專題資料蓋回去（spec 15.5）
    st.session_state["app_project_name"] = project["name"]
    st.session_state["app_start"] = start
    st.session_state["app_deadline"] = deadline

    members = list(st.session_state["members"])
    names = parse_member_names(
        st.session_state.get("guide_names", ""), [member["name"] for member in members]
    )
    for name in names:
        members.append({
            "id": next_member_id(members),
            "name": name,
            "weekly_hours": None,
            "unavailable_dates": [],
            "active": True,
            "skills": [],
            "joined": None,
        })
    st.session_state["members"] = members
    st.session_state["history_label"] = "使用教學設定"
    if names:
        st.toast(f"已新增 {len(names)} 位組員")
    _close()


def _close():
    """（內部用，按鈕回呼）關閉引導，之後不再自動出現。
    輸入：無
    輸出：無
    """
    st.session_state["settings"] = {**st.session_state["settings"], "tutorial_seen": True}
    st.session_state["guide_open"] = False
    for key in ["guide_name", "guide_start", "guide_deadline", "guide_names"]:
        st.session_state.pop(key, None)
