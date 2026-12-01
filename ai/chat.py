# 任務對話與分工意見（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

import json

from ai.client import call_ai, parse_ai_json
from ai.tasks import normalize_task
from logic.task_ops import next_task_id


MAX_CHAT_ROUNDS = 10


def _build_chat_prompt(context, history, message, response_requirements, attachment_text=""):
    recent_history = history[-(MAX_CHAT_ROUNDS * 2) :]
    lines = [
        "請用繁體中文回答。",
        "專題背景：",
        context,
    ]
    if attachment_text:
        lines.extend(["附件文字：", attachment_text])
    lines.append("最近的對話紀錄：")
    for item in recent_history:
        speaker = "組長" if item.get("role") == "user" else "AI"
        lines.append(f"{speaker}：{item.get('content', '')}")
    lines.extend(["這次的訊息：", message, response_requirements])
    return "\n".join(lines)


def _request_chat_json(prompt):
    response, error_kind = call_ai(prompt)
    if not response:
        return None, error_kind
    return parse_ai_json(response), None


def _chat_error_message(error_kind, action):
    messages = {
        "no_key": "還沒設定 AI 金鑰，請見 README 的「AI 設定」，或改用",
        "quota": "AI 免費額度暫時用完，請過一分鐘再試，或改用",
        "timeout": "AI 回應太久，請稍後再試，或改用",
        "error": "AI 沒有回應，請",
    }
    prefix = messages.get(error_kind)
    if prefix is None:
        return "AI 暫時無法回答"
    if error_kind == "error":
        return f"{prefix}{action}或稍後再試"
    return f"{prefix}{action}"


def chat_about_tasks(history, context, tasks, message, attachment_text=""):
    """依使用者要求，請 AI 提出修改後的任務清單（spec 5.3）。
    輸入：history 對話紀錄 list；context 專題背景 str（build_chat_context）；tasks 任務 list；
          message 使用者訊息 str；attachment_text 附件文字 str
    輸出：(回覆 str, 新任務 list 或 None)
    """
    requirements = "\n".join(
        [
            "只回傳 JSON，格式為：{\"reply\": \"回覆文字\", \"tasks\": [{\"id\": \"T1\", \"title\": \"任務名稱\", \"est_hours\": 3, \"category\": null}] 或 null}。",
            "現有任務保留原本的 id，新任務的 id 填 null；沒列出的任務代表刪除；固定的任務必須原樣保留。",
            "tasks 不是 null 時，請回傳完整的新任務清單。",
            "目前任務資料：",
            json.dumps(tasks, ensure_ascii=False),
        ]
    )
    prompt = _build_chat_prompt(
        context,
        history,
        message,
        requirements,
        attachment_text,
    )
    parsed, error_kind = _request_chat_json(prompt)
    if error_kind:
        return _chat_error_message(error_kind, "手動修改任務"), None
    if not isinstance(parsed, dict) or not isinstance(parsed.get("reply"), str):
        return "AI 暫時無法回答", None
    reply = parsed["reply"].strip()
    if not reply:
        return "AI 暫時無法回答", None

    proposed = parsed.get("tasks")
    if proposed is None:
        return reply, None
    if not isinstance(proposed, list):
        return "AI 暫時無法回答", None

    original_by_id = {task.get("id"): task for task in tasks}
    used_tasks = list(tasks)
    new_tasks = []
    seen_existing_ids = set()
    for item in proposed:
        normalized, _ = normalize_task(item)
        if normalized is None:
            continue
        task_id = item.get("id")
        original = original_by_id.get(task_id)
        if original is not None:
            if task_id in seen_existing_ids:
                continue
            seen_existing_ids.add(task_id)
            task = dict(original)
            old_hours = original.get("est_hours")
            task["title"] = normalized["title"]
            task["est_hours"] = normalized["est_hours"]
            task["category"] = normalized["category"]
            if task["est_hours"] != old_hours:
                task["est_source"] = "ai"
        else:
            task = {
                "id": next_task_id(used_tasks),
                "title": normalized["title"],
                "est_hours": normalized["est_hours"],
                "est_source": "ai",
                "category": normalized["category"],
                "assignee": None,
                "locked": False,
                "status": "todo",
                "actual_hours": None,
                "due_date": None,
                "group": None,
                "depends_on": [],
            }
            used_tasks.append(task)
        new_tasks.append(task)

    for index, task in enumerate(tasks):
        if task.get("locked"):
            new_tasks = [item for item in new_tasks if item.get("id") != task.get("id")]
            new_tasks.insert(min(index, len(new_tasks)), dict(task))
    return reply, new_tasks


def chat_about_assignment(history, context, message, tasks, members):
    """依分工摘要回答組長的問題，可提出換人建議（spec 5.3、案例 45）。
    輸入：history 對話紀錄 list；context 專題背景 str（build_chat_context）；message 使用者訊息 str；tasks 任務 list；members 組員 list
    輸出：(回覆 str, 換人建議 dict：任務 id → 組員 id)
    """
    requirements = "\n".join(
        [
            "只回傳 JSON，格式為：{\"reply\": \"回覆文字\", \"changes\": [{\"task\": \"任務 id\", \"to\": \"組員姓名\"}]}。",
            "你只能提出建議，由組長確認效果後決定是否套用；已完成的任務不要移動；任務請用 id。",
            "目前任務資料：",
            json.dumps(tasks, ensure_ascii=False),
            "目前組員資料：",
            json.dumps(members, ensure_ascii=False),
        ]
    )
    prompt = _build_chat_prompt(context, history, message, requirements)
    parsed, error_kind = _request_chat_json(prompt)
    if error_kind:
        return _chat_error_message(error_kind, "手動調整分工"), {}
    if not isinstance(parsed, dict) or not isinstance(parsed.get("reply"), str):
        return "AI 暫時無法回答", {}
    reply = parsed["reply"].strip()
    changes = parsed.get("changes")
    if not reply or not isinstance(changes, list):
        return "AI 暫時無法回答", {}

    task_by_id = {task.get("id"): task for task in tasks}
    active_member_id_by_name = {
        member.get("name"): member.get("id")
        for member in members
        if member.get("active", True) and member.get("name")
    }
    suggestions = {}
    for change in changes:
        if not isinstance(change, dict):
            continue
        task_id = change.get("task")
        task = task_by_id.get(task_id)
        member_id = active_member_id_by_name.get(change.get("to"))
        if (
            task is None
            or task.get("status") == "done"
            or member_id is None
            or member_id == task.get("assignee")
        ):
            continue
        suggestions[task_id] = member_id
    return reply, suggestions
