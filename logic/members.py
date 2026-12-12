# 組員 id、刪除組員、解析貼上的姓名（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

from logic.task_ops import is_all_member_copy


def next_member_id(members):
    """產生下一個組員 id。
    輸入：members 組員 list[dict]
    輸出：下一個組員 id str，例如 "m3"（現有 id 數字部分的最大值加 1）
    """
    largest = 0
    for member in members:
        member_id = str(member.get("id", ""))
        # 只看 "m" 加數字的 id，例如 "m2"；格式不對的 id 略過
        number_text = member_id[1:]
        if member_id.startswith("m") and number_text.isdigit():
            largest = max(largest, int(number_text))
    # 用最大值加 1，刪過組員後也不會跟舊 id 重複
    return "m" + str(largest + 1)


def remove_member(members, tasks, member_id):
    """刪除組員（案例 14）：做過任務的人改為「不再參與」並保留，沒做過的直接移除。
    他那份未完成的「全員參與」任務一併刪除，其他未完成任務改為未指派。
    輸入：members 組員 list[dict]；tasks 任務 list[dict]；member_id 組員 id str
    輸出：(新組員 list, 新任務 list)；不改動傳入的原資料
    """
    # 他有已完成的任務時要保留，完成紀錄與總負擔才不會消失（spec 4.7）
    has_done_task = any(
        task.get("assignee") == member_id and task.get("status") == "done" for task in tasks
    )

    new_members = []
    for member in members:
        if member.get("id") != member_id:
            new_members.append(dict(member))
        elif has_done_task:
            kept = dict(member)
            kept["active"] = False
            new_members.append(kept)

    new_tasks = []
    for task in tasks:
        new_task = dict(task)
        # 他負責的未完成任務：改成未指派並取消固定，讓之後重新分配；已完成的保留在他名下
        if new_task.get("assignee") == member_id and new_task.get("status") != "done":
            if is_all_member_copy(new_task):  # 他那份全員參與直接刪掉，免得別人上台兩次（spec 4.6）
                continue
            new_task["assignee"] = None
            new_task["locked"] = False
        new_tasks.append(new_task)

    return new_members, new_tasks


def parse_member_names(text, existing_names):
    """把貼上的全組姓名拆成新姓名 list（使用教學與側欄共用）。
    輸入：text 貼上的文字 str（逗號、頓號或換行分隔）；existing_names 現有姓名 list
    輸出：新姓名 list，依貼上的順序；去除空白、重複與已經存在的姓名
    """
    # 全形與半形逗號、頓號、分號、換行都當成分隔符號
    for separator in ["，", "、", ";", "；", "\n", "\r"]:
        text = text.replace(separator, ",")

    new_names = []
    for part in text.split(","):
        name = part.strip()
        if name and name not in existing_names and name not in new_names:
            new_names.append(name)
    return new_names
