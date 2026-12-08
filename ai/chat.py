# 任務對話與分工意見（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

from ai.client import call_ai, parse_ai_json
from ai.tasks import HOURS_RULES, normalize_task
from logic.task_ops import CATEGORIES, next_task_id


MAX_CHAT_ROUNDS = 10


def _build_chat_prompt(context, history, message, response_requirements, attachment_text=""):
    recent_history = history[-(MAX_CHAT_ROUNDS * 2) :]
    lines = [
        "請用繁體中文回答。",
        "你是協助小組規劃專題分工的助理，正在和組長對話。",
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


# 對話每次都重送專題背景與最近 10 輪對話，請求比其他功能大，逾時放寬到 30 秒（spec 5.3）
CHAT_TIMEOUT = 30


def _request_chat_json(prompt):
    response, error_kind = call_ai(prompt, timeout=CHAT_TIMEOUT)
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
            "請依組長這次的訊息回覆：",
            "- 組長要修改任務（新增、刪除、改名、改工時、拆開或合併）時，tasks 回傳修改後的完整任務清單；"
            "只是詢問或討論、不需要修改時，tasks 填 null。",
            "- 現有任務保留原本的 id，新任務的 id 填 null；沒列出的任務代表刪除；固定的任務必須原樣保留。",
            "- 新增或修改工時時：" + HOURS_RULES + "專題背景裡已有工時的任務代表這一組的估計尺度，請與它們一致。",
            "- 每個任務的 category 從「" + "、".join(CATEGORIES) + "」選一個；現有任務沒有要改類型時，填背景裡原本的類型。",
            "- reply 用一兩句話說明改了什麼，或回答組長的問題。",
            "- 任務資料與 id 已包含在專題背景中，請依背景內容回傳。",
            "只回傳 JSON，不要任何說明文字，格式為："
            "{\"reply\": \"回覆文字\", \"tasks\": [{\"id\": \"T1\", \"title\": \"任務名稱\", \"est_hours\": 3, \"category\": \"資料蒐集\"}] 或 null}。",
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
            # AI 沒給或給了不在清單內的類型時，保留原本的類型，不要清掉組長的資料
            if normalized["category"] is not None:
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
            "請依組長這次的訊息回覆，需要時提出換人建議：",
            "- 目標：讓每個人的總工時（小時）盡量接近，但不超過自己的可用時間；負載率只用來檢查有沒有人超過可用時間，"
            "不要用負載率比較誰分得多；可以的話把任務交給擅長該類型的人；換的任務越少越好；換了會讓總工時差距變大就不要換。",
            "- 只能移動「未開始」且「未固定」的任務；已完成、進行中與固定的任務都不要移動。",
            "- 只能換給參與中的組員，請用專題背景裡的任務 id 與組員姓名。",
            "- 只是詢問、不需要換人時，changes 回傳空的 list。",
            "- reply 用白話說明理由，以總工時（小時）說明；提到每個人時依專題背景裡的組員順序列出，"
            "不要依工時或負載率高低排序，不要用「最高」「最低」「最多」「最少」等比較字眼，也不要評論誰比較忙、誰比較閒；"
            "提到任務時寫任務名稱，不要只寫 id。",
            "- 你只能提出建議，由組長確認效果後決定是否套用。",
            "只回傳 JSON，不要任何說明文字，格式為：{\"reply\": \"回覆文字\", \"changes\": [{\"task\": \"任務 id\", \"to\": \"組員姓名\"}]}。",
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
        # 固定、已完成與進行中的任務不移動（設計原則 3；進行中的不換人同 4.7）
        if (
            task is None
            or task.get("locked")
            or task.get("status") in ("done", "doing")
            or member_id is None
            or member_id == task.get("assignee")
        ):
            continue
        suggestions[task_id] = member_id
    return reply, suggestions
