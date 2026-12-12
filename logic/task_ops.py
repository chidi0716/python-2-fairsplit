# 任務 id、拆分與合併 AI 任務（負責：B）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

import math

# 擅長項目與任務類型共用的清單（spec 3.1）
CATEGORIES = ["資料蒐集", "文書撰寫", "簡報製作", "上台報告", "程式開發", "美編設計", "統整協調"]


def next_task_id(tasks):
    """產生下一個任務 id。
    輸入：tasks 任務 list[dict]
    輸出：下一個任務 id str，例如 "T3"
    """
    highest_number = 0
    for task in tasks:
        task_number = int(task["id"][1:])
        if task_number > highest_number:
            highest_number = task_number

    return "T" + str(highest_number + 1)


def split_task(tasks, task_id, parts=2):
    """把任務依指定份數拆分（spec 4.6）。
    輸入：tasks 任務 list[dict]；task_id 任務 id str；parts 拆分份數 int
    輸出：拆分後的新 list[dict]
    """
    task_to_split = None
    for task in tasks:
        if task["id"] == task_id:
            task_to_split = task
            break

    if (
        task_to_split is None
        or not isinstance(parts, int)
        or parts < 2
        or task_to_split.get("est_hours") is None
    ):
        return [dict(task) for task in tasks]

    original_hours = task_to_split["est_hours"]
    each_later_part = math.floor(original_hours / parts * 2) / 2
    first_part_hours = original_hours - each_later_part * (parts - 1)
    if first_part_hours < 0.5 or each_later_part < 0.5:
        return tasks

    new_tasks = [dict(task) for task in tasks]
    split_task_index = next(
        index for index, task in enumerate(new_tasks) if task["id"] == task_id
    )
    group_id = task_to_split["id"]
    first_task = new_tasks[split_task_index]
    first_task["title"] = _split_title(task_to_split["title"], 1, parts)
    first_task["est_hours"] = first_part_hours
    first_task["group"] = group_id

    for part_number in range(2, parts + 1):
        new_task = dict(task_to_split)
        new_task["id"] = next_task_id(new_tasks)
        new_task["title"] = _split_title(
            task_to_split["title"],
            part_number,
            parts,
        )
        new_task["est_hours"] = each_later_part
        new_task["assignee"] = None
        new_task["locked"] = False
        new_task["status"] = "todo"
        new_task["actual_hours"] = None
        new_task["group"] = group_id
        new_tasks.append(new_task)

    return new_tasks


def _split_title(title, part_number, parts):
    """產生不超過 30 字的拆分任務名稱。"""
    suffix = f"（{part_number}/{parts}）"
    available_title_length = max(0, 30 - len(suffix))
    return title[:available_title_length] + suffix


def merge_ai_tasks(existing, ai_tasks, mode="replace"):
    """把 AI 拆出的任務併入現有任務（spec 5.4、案例 15）。
    輸入：existing 現有任務 list[dict]；ai_tasks 合法任務 list[dict]；mode 合併模式
    輸出：新 list[dict]，AI 任務依 spec 5.4 補齊欄位
    """
    if mode not in ("replace", "add"):
        raise ValueError("mode 必須是 'replace' 或 'add'")

    merged_tasks = []

    for task in existing:
        if (
            mode == "add"
            or task.get("locked", False)
            or task.get("status") == "done"
        ):
            merged_tasks.append(dict(task))

    next_id_number = int(next_task_id(existing)[1:])

    for ai_task in ai_tasks:
        merged_task = {
            "id": "T" + str(next_id_number),
            "title": ai_task["title"],
            "est_hours": ai_task["est_hours"],
            "est_source": "ai",
            "assignee": None,
            "locked": False,
            "status": "todo",
            "actual_hours": None,
            "due_date": None,
            "group": None,
            "depends_on": [],
            "category": ai_task.get("category"),
        }
        merged_tasks.append(merged_task)
        next_id_number += 1

    return merged_tasks


def copy_task_for_all(tasks, task_id, member_ids):
    """複製任務給所有組員並固定每份任務（spec 4.6）。
    輸入：tasks 任務 list[dict]；task_id 任務 id str；member_ids 組員 id list
    輸出：新的 list[dict]
    """
    task_to_copy = None
    task_index = None
    for index, task in enumerate(tasks):
        if task["id"] == task_id:
            task_to_copy = task
            task_index = index
            break

    if task_to_copy is None or not member_ids:
        return [dict(task) for task in tasks]

    copied_tasks = [dict(task) for task in tasks]
    group_id = task_to_copy["id"]
    original_task = copied_tasks[task_index]
    original_task["title"] = task_to_copy["title"] + "（全員）"
    original_task["assignee"] = member_ids[0]
    original_task["locked"] = True
    original_task["group"] = group_id

    for member_id in member_ids[1:]:
        new_task = dict(task_to_copy)
        new_task["id"] = next_task_id(copied_tasks)
        new_task["title"] = task_to_copy["title"] + "（全員）"
        new_task["assignee"] = member_id
        new_task["locked"] = True
        new_task["status"] = "todo"
        new_task["actual_hours"] = None
        new_task["group"] = group_id
        copied_tasks.append(new_task)

    return copied_tasks


def is_all_member_copy(task):
    """是不是「全員參與」複製出來的任務：有 group 且名稱以「（全員）」結尾（spec 4.6）。輸出 bool。"""
    return bool(task.get("group")) and str(task.get("title", "")).endswith("（全員）")


def add_all_member_copies(tasks, member_id):
    """新加入或恢復參與的組員補上每個未完成「全員參與」群組的一份，指派給他並固定（spec 4.6）。
    輸入：tasks 任務 list[dict]；member_id 組員 id str
    輸出：新的 list[dict]；已經有一份或整組都已完成的不補
    """
    new_tasks = [dict(task) for task in tasks]
    groups = {}
    for task in filter(is_all_member_copy, tasks):
        groups.setdefault(task["group"], []).append(task)
    for copies in groups.values():
        if all(t.get("assignee") != member_id for t in copies) and any(t.get("status") != "done" for t in copies):
            new_tasks.append({**copies[0], "id": next_task_id(new_tasks), "assignee": member_id,
                              "locked": True, "status": "todo", "actual_hours": None})
    return new_tasks
