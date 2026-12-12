# 備份、讀檔相容、純文字摘要、AI 對話的專題背景（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
import json
import math
from datetime import date, timedelta

from logic.capacity import effective_hours
from logic.fairness import calc_assigned_hours, calc_load_rates
from logic.task_ops import CATEGORIES

# 備份檔的格式版本（spec 14）
BACKUP_VERSION = 2

# 沒有專題資料時的預設期間：今天起 4 週（含今天共 28 天，週次算法算出來剛好 4 週）
DEFAULT_PROJECT_DAYS = 28

# 純文字摘要可以勾選的項目（spec 3.1、案例 40），預設都不勾，只列「誰做什麼」
SUMMARY_OPTIONS = ["預計工時", "截止日", "目前進度", "每人合計工時", "可用時數與負載率"]

STATUS_LABELS = {"todo": "未開始", "doing": "進行中", "done": "已完成"}

# 讀檔時要刪掉的舊版欄位（spec 14 讀檔相容）
OLD_PROJECT_FIELDS = ["project_type", "member_level"]
OLD_TASK_FIELDS = ["preferred"]


def normalize_data(project, members, tasks):
    """補齊所有欄位的預設值，並把舊版格式轉成新格式（spec 14、案例 39）。
    輸入：project dict；members 組員 list；tasks 任務 list（可能是舊版或少欄位）
    輸出：(project, members, tasks) 新的資料，不改動傳入的原資料
    """
    return _normalize_project(project), _normalize_members(members), _normalize_tasks(tasks)


def build_backup(project, members, tasks):
    """產生備份檔內容（spec 14）：不含 settings 與 API 金鑰。
    輸入：project dict；members list；tasks list
    輸出：備份 JSON str
    """
    backup = {
        "app": "FairSplit",
        "version": BACKUP_VERSION,
        "project": project,
        "members": members,
        "tasks": tasks,
    }
    return json.dumps(backup, ensure_ascii=False, indent=2)


def parse_backup(text):
    """讀取備份檔，內容經 normalize_data 補齊（spec 14、案例 38）。
    輸入：text 備份檔文字 str
    輸出：(資料 dict 或 None, 錯誤訊息 str 或 None)；
         資料 dict 有 "project"、"members"、"tasks" 三個 key
    """
    not_backup = "這不是 FairSplit 的備份檔"
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None, not_backup

    # 要有 FairSplit 的標記，三份資料的型別也要對
    if not isinstance(data, dict) or data.get("app") != "FairSplit":
        return None, not_backup
    project = data.get("project")
    members = data.get("members")
    tasks = data.get("tasks")
    if not isinstance(project, dict) or not isinstance(members, list) or not isinstance(tasks, list):
        return None, not_backup

    project, members, tasks = normalize_data(project, members, tasks)
    return {"project": project, "members": members, "tasks": tasks}, None


def format_week(start, deadline, today):
    """算出今天是專題的第幾週（spec 4.7 週次）；側欄、主畫面頂端與專題背景共用。
    輸入：start、deadline、today 日期 str
    輸出：str，例如「第 2 週／共 4 週」「尚未開始（共 4 週）」「已過截止日」
    """
    start_date = date.fromisoformat(start)
    deadline_date = date.fromisoformat(deadline)
    today_date = date.fromisoformat(today)
    total_weeks = math.ceil(((deadline_date - start_date).days + 1) / 7)
    if today_date < start_date:
        return f"尚未開始（共 {total_weeks} 週）"
    if today_date > deadline_date:
        return "已過截止日"
    week = (today_date - start_date).days // 7 + 1
    return f"第 {week} 週／共 {total_weeks} 週"


def is_in_progress(project, tasks, today):
    """判斷是不是「專題進行中」（spec 4.7）：今天晚於起始日、不晚於截止日，且至少一個任務有負責人。
    輸入：project dict；tasks list；today 今天日期 str
    輸出：bool
    """
    started = project["start"] < today <= project["deadline"]
    return started and any(task.get("assignee") for task in tasks)


def format_summary(project, members, tasks, capacities, options):
    """產生貼到群組用的純文字分工摘要（spec 3.1、案例 40）。
    輸入：project dict；members list；tasks list；capacities 可用工時 dict；
         options 勾選的項目 set（SUMMARY_OPTIONS 的子集合）
    輸出：多行 str；第一行是專題名稱與截止日，之後每位組員一行
    """
    name = project.get("name") or "專題"
    lines = [f"{name}｜分工（截止 {_short_date(project.get('deadline'))}）"]

    # 「全員參與」的任務另外列一行，不放在個人那一行（案例 40）
    all_member_groups = _all_member_groups(tasks)
    personal_tasks = [task for task in tasks if task.get("group") not in all_member_groups]

    for member in members:
        member_id = member["id"]
        own_tasks = _sort_by_due(task for task in personal_tasks if task.get("assignee") == member_id)
        # 不再參與、而且沒有任務的人不列出
        if not own_tasks and not member.get("active", True):
            continue

        if own_tasks:
            items = "、".join(_summary_item(task, options, with_status=True) for task in own_tasks)
        elif any(task.get("assignee") == member_id for task in tasks):  # 只有全員參與的任務（案例 59）
            items = "（只有全員的任務）"
        else:
            items = "（目前沒有任務）"
        line = f"{member['name']}：{items}"

        # 合計工時包含全員參與的那一份（案例 40）
        total = sum(
            task["est_hours"] for task in tasks
            if task.get("assignee") == member_id and task.get("est_hours") is not None
        )
        if "每人合計工時" in options:
            line += f"　共 {_format_hours(total)} 小時"
        if "可用時數與負載率" in options:
            capacity = capacities.get(member_id, 0)
            if capacity > 0 and member.get("weekly_hours") is None:
                # 沒填時數的人可用時間是估計值，不寫負載率（spec 4.4）
                line += f"　時數未填（以約 {_format_hours(round(capacity, 1))} 小時估算）"
            elif capacity > 0:
                line += f"　可用 {_format_hours(round(capacity, 1))} 小時，負載率 {total / capacity:.2f}"
            else:
                line += "　沒有可用時間"
        lines.append(line)

    unassigned = _sort_by_due(task for task in personal_tasks if task.get("assignee") is None)
    if unassigned:
        lines.append("未指派：" + "、".join(_summary_item(task, options, with_status=True) for task in unassigned))

    # 每個全員參與的群組只列一次，名稱去掉「（全員）」
    shown_groups = []
    all_member_items = []
    for task in _sort_by_due(task for task in tasks if task.get("group") in all_member_groups):
        if task["group"] in shown_groups:
            continue
        shown_groups.append(task["group"])
        plain = dict(task)
        plain["title"] = task["title"].removesuffix("（全員）")
        # 每人的進度不同，全員那一行不標進度
        all_member_items.append(_summary_item(plain, options, with_status=False))
    if all_member_items:
        lines.append("全員：" + "、".join(all_member_items))

    return "\n".join(lines)


def build_chat_context(project, members, tasks, capacities, today):
    """產生 AI 對話每次都要重送的專題背景（spec 5.3「AI 對話的共同規則」第 1 點、案例 47）。
    輸入：project dict；members list；tasks list；capacities 可用工時 dict；today 今天日期 str
    輸出：多行 str，包含專題、組員、任務表（含任務 id）與每人的可用工時和負載率
    """
    name_by_id = {member["id"]: member["name"] for member in members}
    hours_by_id = effective_hours(members, tasks, project["start"], project["deadline"])

    lines = ["【專題】"]
    lines.append(f"名稱：{project.get('name') or '（未命名）'}")
    if project.get("description"):
        lines.append(f"描述：{project['description']}")
    lines.append(
        f"期間：{project['start']} 到 {project['deadline']}；今天 {today}，"
        f"{format_week(project['start'], project['deadline'], today)}"
    )

    lines.append("【組員】")
    for member in members:
        if member.get("weekly_hours") is None:
            hours_text = f"每週沒填，以 {_format_hours(round(hours_by_id[member['id']], 1))} 小時估算"
        else:
            hours_text = f"每週 {_format_hours(member['weekly_hours'])} 小時"
        skills_text = "、".join(member.get("skills", [])) or "沒填"
        parts = [member["name"], hours_text, f"擅長：{skills_text}"]
        if not member.get("active", True):
            parts.append("不再參與")
        if member.get("joined"):
            parts.append(f"{member['joined']} 加入")
        lines.append("｜".join(parts))

    lines.append("【任務】（格式：id 名稱｜工時｜類型｜截止日｜負責人｜狀態｜固定｜實際工時）")
    if not tasks:
        lines.append("（目前沒有任務）")
    for task in tasks:
        hours = "待估" if task.get("est_hours") is None else f"{_format_hours(task['est_hours'])} 小時"
        due = f"{_short_date(task['due_date'])} 前" if task.get("due_date") else "沒有截止日"
        assignee = name_by_id.get(task.get("assignee"), "尚未指派")
        parts = [
            f"{task['id']} {task['title']}",
            hours,
            task.get("category") or "沒有類型",
            due,
            assignee,
            STATUS_LABELS.get(task.get("status"), "未開始"),
            "固定" if task.get("locked") else "未固定",
        ]
        if task.get("actual_hours") is not None:
            parts.append(f"實際 {_format_hours(task['actual_hours'])} 小時")
        lines.append("｜".join(parts))

    lines.append("【每人的可用工時與負載率】")
    if not any(task.get("assignee") for task in tasks):
        lines.append("尚未分配")
    else:
        assigned_hours = calc_assigned_hours(tasks, capacities)
        load_rates = calc_load_rates(tasks, capacities)
        for member in members:
            capacity = capacities.get(member["id"], 0)
            member_tasks = [
                task for task in tasks if task.get("assignee") == member["id"]
            ]
            assigned = sum(
                task["est_hours"]
                for task in member_tasks
                if task.get("est_hours") is not None
            )
            if capacity <= 0:
                lines.append(
                    f"{member['name']}：沒有可用時間（未參與），已分配 "
                    f"{_format_hours(assigned)} 小時，負載率不計算"
                )
                continue
            lines.append(
                f"{member['name']}：可用 {_format_hours(round(capacity, 1))} 小時，"
                f"已分配 {_format_hours(assigned_hours.get(member['id'], 0))} 小時，"
                f"負載率 {load_rates.get(member['id'], 0):.2f}"
            )

    return "\n".join(lines)


# ---------- 以下是本檔內部用的小函式 ----------

def _normalize_project(project):
    """（內部用）補齊專題欄位，刪除舊版欄位；日期壞掉時改用預設值。"""
    today = date.today()
    defaults = {
        "name": "",
        "description": "",
        "start": today.isoformat(),
        "deadline": (today + timedelta(days=DEFAULT_PROJECT_DAYS - 1)).isoformat(),
    }
    new_project = {**defaults, **(project if isinstance(project, dict) else {})}
    for field in OLD_PROJECT_FIELDS:
        new_project.pop(field, None)
    for field in ["name", "description"]:
        if not isinstance(new_project[field], str):
            new_project[field] = ""
    # 日期格式不對時改用預設值，避免之後計算可用工時時出錯
    if _parse_date(new_project["start"]) is None:
        new_project["start"] = defaults["start"]
    if _parse_date(new_project["deadline"]) is None:
        new_project["deadline"] = defaults["deadline"]
    return new_project


def _normalize_members(members):
    """（內部用）補齊組員欄位：weekly_hours 為 0 或不是數字時改為 null（spec 14）。"""
    new_members = []
    for member in members if isinstance(members, list) else []:
        if not isinstance(member, dict) or "id" not in member:
            continue
        new_member = dict(member)
        new_member["name"] = str(member.get("name") or member["id"])
        hours = _to_number(member.get("weekly_hours"))
        # 舊版沒填會存成 0；新版用 null 代表「和大家一樣」（spec 4.2）
        new_member["weekly_hours"] = hours if hours is not None and hours > 0 else None
        new_member["unavailable_dates"] = [
            day for day in _as_list(member.get("unavailable_dates")) if _parse_date(day) is not None
        ]
        new_member["active"] = member.get("active", True) is not False
        new_member["skills"] = [skill for skill in _as_list(member.get("skills")) if skill in CATEGORIES]
        joined = member.get("joined")
        new_member["joined"] = joined if _parse_date(joined) is not None else None
        new_members.append(new_member)
    return new_members


def _normalize_tasks(tasks):
    """（內部用）補齊任務欄位，刪除舊版的 preferred；工時不是數字時改為 null（spec 14）。"""
    new_tasks = []
    for task in tasks if isinstance(tasks, list) else []:
        if not isinstance(task, dict) or "id" not in task:
            continue
        new_task = dict(task)
        for field in OLD_TASK_FIELDS:
            new_task.pop(field, None)
        new_task["title"] = str(task.get("title") or "")
        new_task["est_hours"] = _to_number(task.get("est_hours"))
        new_task["est_source"] = task.get("est_source") if task.get("est_source") in ("ai", "manual") else "manual"
        new_task["category"] = task.get("category") if task.get("category") in CATEGORIES else None
        due_date = task.get("due_date")
        new_task["due_date"] = due_date if _parse_date(due_date) is not None else None
        new_task["group"] = task.get("group") if isinstance(task.get("group"), str) else None
        new_task["assignee"] = task.get("assignee") if isinstance(task.get("assignee"), str) else None
        new_task["locked"] = task.get("locked") is True
        new_task["status"] = task.get("status") if task.get("status") in STATUS_LABELS else "todo"
        new_task["actual_hours"] = _to_number(task.get("actual_hours"))
        new_task["depends_on"] = [item for item in _as_list(task.get("depends_on")) if isinstance(item, str)]
        new_tasks.append(new_task)
    return new_tasks


def _parse_date(text):
    """（內部用）把 "YYYY-MM-DD" 轉成 date；格式不對回傳 None。"""
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def _to_number(value):
    """（內部用）數字原樣回傳（轉成 float），其他（含 bool、字串、null）回傳 None。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if math.isnan(value):
        return None
    return float(value)


def _as_list(value):
    """（內部用）不是 list 時當成空 list。"""
    return list(value) if isinstance(value, list) else []


def _format_hours(hours):
    """（內部用）工時顯示：整數不顯示小數點，例如 3.0 → "3"、2.5 → "2.5"。"""
    return f"{hours:g}"


def _short_date(text):
    """（內部用）"2026-12-10" → "12/10"；沒有日期回傳空字串。"""
    day = _parse_date(text)
    return f"{day.month}/{day.day}" if day else ""


def _sort_by_due(tasks):
    """（內部用）依截止日排序，沒有截止日的排最後；同一天保留原本的順序。"""
    return sorted(tasks, key=lambda task: (task.get("due_date") is None, task.get("due_date") or ""))


def _all_member_groups(tasks):
    """（內部用）找出「全員參與」的群組：同一 group 的任務名稱都以「（全員）」結尾（spec 4.6）。"""
    groups = {}
    for task in tasks:
        if task.get("group"):
            groups.setdefault(task["group"], []).append(task)
    return {
        group for group, members_tasks in groups.items()
        if all(task["title"].endswith("（全員）") for task in members_tasks)
    }


def _summary_item(task, options, with_status):
    """（內部用）摘要裡的一個任務，例如「寫報告（3 小時，12/10 前，已完成）」。"""
    details = []
    if "預計工時" in options:
        details.append("待估" if task.get("est_hours") is None else f"{_format_hours(task['est_hours'])} 小時")
    if "截止日" in options and task.get("due_date"):
        details.append(f"{_short_date(task['due_date'])} 前")
    # 只標「已完成」「進行中」，未開始不寫（案例 40）
    if with_status and "目前進度" in options and task.get("status") in ("done", "doing"):
        details.append(STATUS_LABELS[task["status"]])
    if details:
        return f"{task['title']}（{'，'.join(details)}）"
    return task["title"]
