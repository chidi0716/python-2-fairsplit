# 主程式：初始化、側欄、分頁、告知彈窗、自動存檔（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
import copy
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

from logic.capacity import DEFAULT_WEEKLY_HOURS, calc_capacity, effective_hours
from logic.export import build_backup, format_week, is_in_progress, normalize_data, parse_backup
from logic.members import next_member_id, parse_member_names, remove_member
from logic.planner import assign_tasks
from logic.task_ops import add_all_member_copies
from logic.storage import load_json, save_json
from ui.assign import render_assign_section
from ui.availability import render_availability_tab
from ui.guide import open_guide, render_guide
from ui.metrics import render_metrics_section
from ui.reassign import render_reassign_section
from ui.state import refresh_capacities, render_undo_buttons, set_history_label, track_history, update_tasks
from ui.tasks import render_tasks_tab

# 資料夾以本檔所在位置為基準，從其他資料夾啟動也讀得到（spec 13）
DATA_DIR = Path(__file__).parent / "data"
DEMO_DIR = DATA_DIR / "demo"

# 15.2 的共用 key；其他 key 都是各畫面自用的暫存 key
SHARED_KEYS = ["project", "members", "tasks", "tasks_version", "history", "history_base", "history_label",
               "redo", "capacities", "settings"]

# 告知彈窗的版本：內容改變時加 1，已同意過的人會再看到一次（spec 5.6）
NOTICE_VERSION = 2

# 彈窗裡寫的 AI 服務名稱（spec 5.5 選定的服務）
AI_SERVICE_NAME = "Google Gemini"

# 自動存檔的四個檔案：session_state 的 key → (檔名, 存檔時外層的 key；None 代表整個 dict)
DATA_FILES = {
    "project": ("project.json", None),
    "members": ("members.json", "members"),
    "tasks": ("tasks.json", "tasks"),
    "settings": ("settings.json", None),
}

DEFAULT_SETTINGS = {"notice_accepted": False, "notice_version": 0, "ai_enabled": False, "tutorial_seen": False}


def init_state():
    """初始化 session_state：第一次執行時從 data/ 讀資料並補齊欄位（spec 14、15.2）。
    輸入：無
    輸出：無
    """
    if "project" not in st.session_state:
        raw = {}
        for key, (file_name, wrapper) in DATA_FILES.items():
            default = {wrapper: []} if wrapper else {}
            raw[key] = load_json(str(DATA_DIR / file_name), default)
        project, members, tasks = normalize_data(
            raw["project"], raw["members"].get("members", []), raw["tasks"].get("tasks", [])
        )
        st.session_state["project"] = project
        st.session_state["members"] = members
        st.session_state["tasks"] = tasks
        st.session_state["settings"] = _normalize_settings(raw["settings"])
        # 記下讀到的內容與檔案修改時間，存檔時用來判斷「有沒有變動」與「有沒有被別處改過」
        st.session_state["app_saved"] = copy.deepcopy(raw)
        st.session_state["app_mtimes"] = {key: _file_mtime(key) for key in DATA_FILES}
    if "tasks_version" not in st.session_state:
        st.session_state["tasks_version"] = 0
    if "history" not in st.session_state:
        st.session_state["history"] = []
    if "redo" not in st.session_state:
        st.session_state["redo"] = []
    if "capacities" not in st.session_state:
        st.session_state["capacities"] = {}


def show_notice():
    """顯示資料使用告知彈窗（spec 5.6）：第一次使用，或告知內容更新後再顯示一次。
    輸入：無
    輸出：無
    """
    settings = st.session_state["settings"]
    must_choose = (
        not settings.get("notice_accepted", False)
        or settings.get("notice_version", 0) < NOTICE_VERSION
    )
    # 側欄按「資料使用說明」時設成 True，選完才清掉
    reopened = st.session_state.get("app_show_notice", False)
    if not must_choose and not reopened:
        return

    _notice_dialog()
    if must_choose:
        # 還沒選擇前不顯示主畫面（spec 5.6）
        st.stop()


def render_sidebar():
    """畫出側欄：專題期間、組員名單、資料備份、新專題、試用範例、說明按鈕（spec 3.1）。
    輸入：無
    輸出：無
    """
    st.sidebar.header("FairSplit")
    _render_project_info()
    st.sidebar.divider()
    _render_member_list()
    st.sidebar.divider()
    _render_data_tools()
    st.sidebar.divider()
    help_column, notice_column = st.sidebar.columns(2)
    help_column.button("使用教學", on_click=open_guide, width="stretch")
    notice_column.button(
        "資料使用說明",
        on_click=lambda: st.session_state.update({"app_show_notice": True}),
        width="stretch",
    )


def save_all():
    """自動存檔：只把和上次讀寫時不同的資料寫回 data/（spec 15.2）。
    檔案在這次讀取後被別處（例如另一個分頁）改過時不寫入，改為提示重新整理。
    輸入：無
    輸出：無
    """
    saved = st.session_state.setdefault("app_saved", {})
    mtimes = st.session_state.setdefault("app_mtimes", {})
    conflict = False
    for key, (file_name, wrapper) in DATA_FILES.items():
        data = {wrapper: st.session_state[key]} if wrapper else st.session_state[key]
        if saved.get(key) == data:
            continue
        # 有記錄修改時間時才檢查；載入範例、還原備份等動作會清掉紀錄，直接覆寫
        if key in mtimes and _file_mtime(key) != mtimes[key]:
            conflict = True
            continue
        save_json(str(DATA_DIR / file_name), data)
        saved[key] = copy.deepcopy(data)
        mtimes[key] = _file_mtime(key)
    if conflict:
        st.error("資料在其他分頁被修改過，這次的修改沒有存檔。請重新整理頁面，讀入最新的資料。")


# ---------- 以下是 app.py 內部用的小函式 ----------

def _normalize_settings(loaded):
    """（內部用）補齊 settings 的欄位；舊檔沒有 notice_version 時視為 1（spec 14）。"""
    settings = {**DEFAULT_SETTINGS, **loaded}
    if loaded.get("notice_accepted") and "notice_version" not in loaded:
        settings["notice_version"] = 1
    return settings


def _file_mtime(key):
    """（內部用）資料檔的修改時間；檔案不存在時回傳 None。"""
    path = DATA_DIR / DATA_FILES[key][0]
    return path.stat().st_mtime_ns if path.exists() else None


def _parse_date(text):
    """（內部用）把 "YYYY-MM-DD" 轉成 date；格式不對時回傳 None。"""
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def _short_date(text):
    """（內部用）"2026-12-01" → "12/1"。"""
    day = date.fromisoformat(text)
    return f"{day.month}/{day.day}"


# dismissible=False：不顯示關閉鈕，一定要選一個選項（需要 Streamlit 1.48 以上）
@st.dialog("FairSplit 會記錄哪些資料", width="large", dismissible=False)
def _notice_dialog():
    """（內部用）資料使用告知彈窗的內容（spec 5.6）。
    輸入：無
    輸出：無；按下選項時寫入 settings
    """
    st.markdown(
        "- 專題描述、任務、組員名稱與可用時間，每次修改後自動存在這台電腦的 data/ 資料夾，不會上傳。\n"
        "- 使用 AI 功能時，會把專題描述、上傳的檔案與圖片、任務、組員姓名與擅長項目、"
        f"截止日與可用時間描述句送到 {AI_SERVICE_NAME} API。\n"
        "- Google 可能使用送出的內容改進其產品；圖片與檔案會原樣送出，請先裁掉不想送出的內容。\n"
        "- 可用時間只用於計算工時，不顯示原因，也不做個人排名。\n"
        "- 可以隨時下載備份；刪除 data/ 資料夾或按「新專題」即可清除全部資料。"
    )
    agree_column, manual_column = st.columns(2)
    if agree_column.button("同意並開始", type="primary", width="stretch"):
        _save_notice_choice(ai_enabled=True)
    if manual_column.button("不使用 AI，只用手動輸入", width="stretch"):
        _save_notice_choice(ai_enabled=False)


def _save_notice_choice(ai_enabled):
    """（內部用）記下告知彈窗的選擇並關閉彈窗；本次執行最後由 save_all 寫入。
    輸入：ai_enabled 是否啟用 AI bool
    輸出：無
    """
    st.session_state["settings"] = {
        **st.session_state["settings"],
        "notice_accepted": True,
        "notice_version": NOTICE_VERSION,
        "ai_enabled": ai_enabled,
    }
    st.session_state["app_show_notice"] = False
    st.rerun()


def _render_project_info():
    """（內部用）側欄頂端的專題期間與週次，以及專題名稱、起始日、截止日的設定。
    輸入：無
    輸出：無；合法時寫回 project
    """
    project = st.session_state["project"]
    week_text = format_week(project["start"], project["deadline"], date.today().isoformat())
    st.sidebar.markdown(
        f"**{project['name'] or '（未命名專題）'}**  \n"
        f"專題期間 {_short_date(project['start'])}–{_short_date(project['deadline'])}・{week_text}"
    )

    # 元件的 key 第一次出現時才從 project 帶入，之後由元件自己保存畫面上的值（spec 15.5）
    if "app_project_name" not in st.session_state:
        st.session_state["app_project_name"] = project["name"]
    if "app_start" not in st.session_state:
        st.session_state["app_start"] = _parse_date(project["start"])
    if "app_deadline" not in st.session_state:
        st.session_state["app_deadline"] = _parse_date(project["deadline"])

    with st.sidebar.expander("修改專題名稱與期間", key="app_project_expander"):
        name = st.text_input("專題名稱", key="app_project_name")
        start = st.date_input("起始日", key="app_start")
        deadline = st.date_input("截止日", key="app_deadline")

    new_project = dict(project)
    new_project["name"] = name.strip()
    if start > deadline:
        # 日期不合法時保留原本的日期，不寫回
        st.sidebar.error("起始日不可晚於截止日")
    else:
        new_project["start"] = start.isoformat()
        new_project["deadline"] = deadline.isoformat()

    # 有變動才寫回，避免每次重跑都換掉 project
    if new_project != project:
        st.session_state["project"] = new_project


def _render_member_list():
    """（內部用）側欄的組員名單：改名、刪除或不再參與、恢復參與、新增（可一次貼上多人）。
    輸入：無
    輸出：無
    """
    st.sidebar.subheader("組員")
    members = st.session_state["members"]
    tasks = st.session_state["tasks"]
    if not members:
        st.sidebar.caption("目前沒有組員，請在下方新增。")

    for member in members:
        member_id = member["id"]
        name_column, edit_column = st.sidebar.columns([3, 2], vertical_alignment="center")
        if member.get("active", True):
            name_column.write(member["name"])
        else:
            name_column.markdown(f"{member['name']} :gray[（不再參與）]")

        with edit_column.popover("編輯", width="stretch"):
            rename_key = "app_rename_" + member_id
            if rename_key not in st.session_state:
                st.session_state[rename_key] = member["name"]
            st.text_input("姓名", key=rename_key)
            st.button("儲存姓名", key="app_rename_save_" + member_id, on_click=_rename_member, args=(member_id,))
            st.divider()
            if not member.get("active", True):
                st.button("恢復參與", key="app_restore_member_" + member_id,
                          on_click=_set_member_active, args=(member_id, True))
                continue
            # 先說清楚會改哪些東西，再讓使用者按（設計原則 4）
            unfinished = [t for t in tasks if t.get("assignee") == member_id and t.get("status") != "done"]
            has_done = any(t.get("assignee") == member_id and t.get("status") == "done" for t in tasks)
            effects = []
            if unfinished:
                effects.append(f"他負責的 {len(unfinished)} 個未完成任務會改為未指派（全員參與的那份直接刪除）")
            if has_done:
                effects.append("他有已完成的任務，會改為「不再參與」並保留完成紀錄")
                label = "改為不再參與"
            else:
                effects.append("會從名單移除")
                label = "刪除"
            st.caption("；".join(effects) + "。")
            # 先勾「確定」才能按，避免誤刪（spec 3.1）
            sure = st.checkbox("確定", key="app_delete_confirm_" + member_id)
            st.button(label, key="app_delete_" + member_id, disabled=not sure,
                      on_click=_delete_member, args=(member_id,))

    # 用 form 讓「新增」後自動清空輸入框
    project = st.session_state["project"]
    started = date.today().isoformat() > project["start"]
    with st.sidebar.form("app_add_member_form", clear_on_submit=True):
        names_text = st.text_area("新增組員（多人用逗號、頓號或換行分隔）", height=68)
        joined = None
        if started:
            # 專題開始後才加入的人，可用工時從加入那天算起（spec 4.2）
            joined = st.date_input("從哪天開始參與", value=date.today())
        submitted = st.form_submit_button("新增")
    if submitted:
        _add_members(names_text, joined)


def _add_members(text, joined):
    """（內部用）新增組員：每週時數留空（和大家一樣），擅長項目之後在分頁 2 填。
    輸入：text 貼上的姓名 str；joined 加入日期 date 或 None
    輸出：無；沒有可新增的姓名時在側欄提示
    """
    members = st.session_state["members"]
    names = parse_member_names(text, [member["name"] for member in members])
    if not names:
        st.sidebar.warning("沒有可新增的姓名（空白或已經在名單裡）")
        return

    project = st.session_state["project"]
    joined_text = None
    if joined is not None and joined.isoformat() > project["start"]:
        joined_text = joined.isoformat()
    new_members = list(members)
    for name in names:
        new_members.append({
            "id": next_member_id(new_members),
            "name": name,
            "weekly_hours": None,
            "unavailable_dates": [],
            "active": True,
            "skills": [],
            "joined": joined_text,
        })
    st.session_state["members"] = new_members
    # 新組員也要有每個「全員參與」任務的一份（spec 4.6）
    tasks = st.session_state["tasks"]
    for member in new_members[len(members):]:
        tasks = add_all_member_copies(tasks, member["id"])
    if tasks != st.session_state["tasks"]:
        update_tasks(tasks)
    set_history_label("新增組員")
    st.toast("已新增：" + "、".join(names))
    st.rerun()


def _rename_member(member_id):
    """（內部用，按鈕回呼）改名；姓名不可空白也不可和別人重複。
    輸入：member_id 組員 id str
    輸出：無
    """
    new_name = st.session_state["app_rename_" + member_id].strip()
    members = st.session_state["members"]
    other_names = [member["name"] for member in members if member["id"] != member_id]
    if not new_name or new_name in other_names:
        st.toast("姓名不可空白，也不可和其他組員重複")
        return
    st.session_state["members"] = [
        {**member, "name": new_name} if member["id"] == member_id else member for member in members
    ]
    set_history_label("組員改名")
    st.toast(f"已改名為{new_name}")


def _delete_member(member_id):
    """（內部用，按鈕回呼）刪除組員；做過任務的人改為不再參與（案例 14）。
    輸入：member_id 組員 id str
    輸出：無
    """
    name = next(member["name"] for member in st.session_state["members"] if member["id"] == member_id)
    new_members, new_tasks = remove_member(st.session_state["members"], st.session_state["tasks"], member_id)
    st.session_state["members"] = new_members
    if new_tasks != st.session_state["tasks"]:
        update_tasks(new_tasks)
    set_history_label(f"刪除{name}")
    st.session_state.pop("app_rename_" + member_id, None)
    kept = any(member["id"] == member_id for member in new_members)
    st.toast(f"已將{name}改為不再參與" if kept else f"已刪除{name}")


def _set_member_active(member_id, active):
    """（內部用，按鈕回呼）恢復參與。
    輸入：member_id 組員 id str；active bool
    輸出：無
    """
    st.session_state["members"] = [
        {**member, "active": active} if member["id"] == member_id else member
        for member in st.session_state["members"]
    ]
    if active:
        restored = add_all_member_copies(st.session_state["tasks"], member_id)
        if restored != st.session_state["tasks"]:
            update_tasks(restored)
    set_history_label("恢復參與")


def _render_data_tools():
    """（內部用）側欄的資料備份（下載、還原）、新專題與試用範例（spec 3.1）。
    輸入：無
    輸出：無
    """
    backup_text = build_backup(
        st.session_state["project"], st.session_state["members"], st.session_state["tasks"]
    )
    backup_name = f"FairSplit備份_{date.today().isoformat()}.json"

    with st.sidebar.expander("資料備份", key="app_backup_expander"):
        st.download_button("下載備份", data=backup_text, file_name=backup_name,
                           mime="application/json", width="stretch")
        st.file_uploader("還原備份（會覆蓋目前的資料）", type=["json"], key="app_restore_file")
        if st.session_state.get("app_restore_file") is not None:
            st.button("確定還原", type="primary", on_click=_restore_backup, width="stretch")
        error = st.session_state.pop("app_restore_error", None)
        if error:
            st.error(error)

    with st.sidebar.expander("新專題", key="app_new_expander"):
        st.caption("會清空專題、組員與任務。")
        st.download_button("先下載備份", data=backup_text, file_name=backup_name,
                           mime="application/json", key="app_new_backup", width="stretch")
        st.button("確定清空，開始新專題", on_click=_new_project, width="stretch")

    with st.sidebar.expander("試用範例", key="app_demo_expander"):
        st.caption("會覆蓋目前的資料。")
        st.button("載入範例：只有專題說明與組員", key="app_demo_blank", on_click=_load_demo, args=(0, False),
                  width="stretch")
        st.button("載入範例：剛開始分工", key="app_demo_start", on_click=_load_demo, args=(0,),
                  width="stretch")
        st.button("載入範例：專題進行中（第 2 週）", key="app_demo_progress", on_click=_load_demo, args=(7,),
                  width="stretch")


def _reset_page_keys():
    """（內部用）換成另一份資料後，清掉 15.2 以外的所有暫存 key（spec 15.2）。
    修改歷史保留，換資料之後仍可以「返回上一步」回到原本的資料。"""
    for key in list(st.session_state.keys()):
        if key not in SHARED_KEYS:
            del st.session_state[key]


def _replace_data(project, members, tasks, label):
    """（內部用）用另一份資料取代目前的專題、組員與任務；label 是這一步在「返回上一步」顯示的名稱。"""
    _reset_page_keys()
    st.session_state["project"] = project
    st.session_state["members"] = members
    update_tasks(tasks, undo_label=label)


def _restore_backup():
    """（內部用，按鈕回呼）讀取上傳的備份檔並覆蓋目前資料。"""
    uploaded = st.session_state.get("app_restore_file")
    if uploaded is None:
        return
    data, error = parse_backup(uploaded.getvalue().decode("utf-8", errors="replace"))
    if error:
        st.session_state["app_restore_error"] = error
        return
    _replace_data(data["project"], data["members"], data["tasks"], "還原備份")
    st.toast("已還原備份")


def _new_project():
    """（內部用，按鈕回呼）清空資料，開始新專題，並打開使用教學。"""
    project, _, _ = normalize_data({}, [], [])
    _replace_data(project, [], [], "新專題")
    open_guide()
    st.toast("已清空，開始新專題")


def _load_demo(days_ago, with_tasks=True):
    """（內部用，按鈕回呼）載入 data/demo/ 的範例，日期平移成起始日為 days_ago 天前。
    days_ago 為 0 時是「剛開始分工」：範例裡已完成的任務改回未開始、未指派。
    days_ago 為 7 時是「專題進行中（第 2 週）」：先用貪心法分配好，並把一個任務設為進行中。
    with_tasks 為 False 時是「只有專題說明與組員」：不載入任務，組員的時數與擅長照範例填好，
    但最後一位組員的每週時數留空（模擬還沒填的人），從 AI 拆任務開始體驗。
    輸入：days_ago int、with_tasks bool
    輸出：無
    """
    project, members, tasks = normalize_data(
        load_json(str(DEMO_DIR / "project.json"), {}),
        load_json(str(DEMO_DIR / "members.json"), {"members": []})["members"],
        load_json(str(DEMO_DIR / "tasks.json"), {"tasks": []})["tasks"],
    )
    # 範例檔不見時不要清掉現有資料，也不要顯示「已載入」
    if not members or not tasks:
        st.toast("找不到範例資料（data/demo/），目前的資料沒有變動")
        return
    # 範例檔的日期是固定的，平移到今天附近，Demo 時才不會一載入就過期（spec 7.1）
    new_start = date.today() - timedelta(days=days_ago)
    shift = new_start - date.fromisoformat(project["start"])

    def move(text):
        return (date.fromisoformat(text) + shift).isoformat() if text else text

    project["start"] = move(project["start"])
    project["deadline"] = move(project["deadline"])
    for member in members:
        member["unavailable_dates"] = [move(day) for day in member["unavailable_dates"]]
        member["joined"] = move(member["joined"])
    for task in tasks:
        task["due_date"] = move(task["due_date"])
    if days_ago == 0:
        # 剛開始分工：範例裡已完成的任務改回未開始、未指派（固定的任務保留負責人）
        tasks = [{**task, "status": "todo", "assignee": None, "actual_hours": None}
                 if task["status"] == "done" else task for task in tasks]
    if not with_tasks:
        tasks = []
        # 模擬有人還沒填時間：最後一位的每週時數留空，擅長項目保留（以估計值計算，spec 4.2）
        members[-1]["weekly_hours"] = None

    if days_ago > 0:
        hours = effective_hours(members, tasks, project["start"], project["deadline"])
        capacities = {
            member["id"]: calc_capacity({**member, "weekly_hours": hours[member["id"]]},
                                        project["start"], project["deadline"])
            for member in members
        }
        skills = {member["id"]: member["skills"] for member in members}
        result = assign_tasks(tasks, capacities, skills)
        for task in tasks:
            if task["status"] != "done" and task["id"] in result:
                task["assignee"] = result[task["id"]]
        doing = next((task for task in tasks if task["status"] == "todo" and task["assignee"]), None)
        if doing:
            doing["status"] = "doing"

    _replace_data(project, members, tasks, "載入範例")
    st.toast("已載入範例資料")


# 頂端三個步驟的狀態圖示（Material 圖示，和對話頭像同一套風格）
STEP_ICONS = {
    "done": ":green[:material/check_circle:]",
    "warn": ":orange[:material/error:]",
    "todo": ":gray[:material/radio_button_unchecked:]",
}


def _render_progress_line():
    """（內部用）主畫面頂端會變的使用狀態（spec 3.1）。"""
    tasks = st.session_state["tasks"]
    active_members = [member for member in st.session_state["members"] if member.get("active", True)]
    filled = [member for member in active_members if member.get("weekly_hours") is not None]

    # 每一步：(狀態, 說明)；狀態 done／warn／todo 決定圖示顏色
    if tasks:
        step_tasks = ("done", f"{len(tasks)} 個任務")
    else:
        step_tasks = ("todo", "還沒有任務")
    if not st.session_state["members"]:
        step_time = ("todo", "還沒有組員")
    elif not active_members:
        step_time = ("warn", "還沒有參與的組員")
    elif len(filled) == len(active_members):
        step_time = ("done", f"{len(filled)}/{len(active_members)} 人已填")
    elif not filled and not any(task.get("est_hours") is not None for task in tasks):
        # 沒有人填、也還沒有有工時的任務時，每人先用預設值（spec 4.2）
        step_time = ("warn", f"0/{len(active_members)} 人已填，先以每人每週 {DEFAULT_WEEKLY_HOURS} 小時估算")
    else:
        step_time = ("warn", f"{len(filled)}/{len(active_members)} 人已填，沒填的以估計值計算")
    # 只看還沒完成、有工時的任務：已完成的任務有負責人，不代表其他任務都分好了
    assignable = [task for task in tasks if task.get("status") != "done" and task.get("est_hours") is not None]
    unassigned = [task for task in assignable if not task.get("assignee")]
    if not any(task.get("assignee") for task in tasks):
        step_assign = ("todo", "尚未分配")
    elif unassigned:
        step_assign = ("warn", f"還有 {len(unassigned)} 個未指派")
    else:
        step_assign = ("done", "全部已分配")
    for column, title, (state, text) in zip(
        st.columns(3), ["1　任務", "2　可用時間", "3　分配"], [step_tasks, step_time, step_assign]
    ):
        with column.container(border=True):
            st.markdown(f"{STEP_ICONS[state]}&nbsp; **{title}**")
            st.caption(text)

    project = st.session_state["project"]
    today = date.today().isoformat()
    if is_in_progress(project, tasks, today):
        st.info(f"**專題進行中：{format_week(project['start'], project['deadline'], today)}**　"
                "到「分配與指標」更新進度")


st.set_page_config(page_title="FairSplit 公平分工引擎", layout="wide")
# 介面樣式（spec 3.1）：上傳區塊的英文換成中文；提示訊息移到右下角，不蓋住頂端的步驟卡片
st.markdown("""<style>[data-testid="stFileUploaderDropzone"] :is(button p, [data-testid="stFileUploaderDropzoneInstructions"] span){font-size:0}
[data-testid="stFileUploaderDropzone"] button p::after{content:"選擇檔案";font-size:.875rem}
[data-testid="stFileUploaderDropzoneInstructions"] span::after{content:"或把檔案拖曳到這裡（每個最多 200 MB）";font-size:.8rem}
[data-testid="stToastContainer"]{top:auto;bottom:1rem}</style>""", unsafe_allow_html=True)
init_state()
show_notice()
render_sidebar()
# 按鈕回呼（例如分配、採用、新專題）在畫面之前就改了資料，先記進歷史，表格旁的「返回上一步」才會是最新的
track_history()
undo_slot = st.container()
if render_guide():
    # 顯示使用教學時不畫分頁，但仍要存檔（例如剛在告知彈窗做的選擇）；有修改歷史時在上方放返回按鈕，
    # 不小心按了「新專題」也能直接返回
    if st.session_state["history"] or st.session_state["redo"]:
        with undo_slot:
            render_undo_buttons("guide")
    track_history()
    save_all()
    st.stop()

_render_progress_line()
# 畫分頁前先重算可用工時，三個分頁讀到的才都是最新值（spec 15.5）
refresh_capacities()
tab_tasks, tab_availability, tab_assign = st.tabs(["任務", "可用時間", "分配與指標"])
with tab_tasks:
    render_tasks_tab()
with tab_availability:
    render_availability_tab()
with tab_assign:
    # 專題進行中時，追進度放在最上方（spec 3.1）
    render_reassign_section()
    render_assign_section()
    st.divider()
    render_metrics_section()

# 每次執行的最後自動存檔（spec 15.2）
track_history()
save_all()
