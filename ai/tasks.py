# AI 拆任務與驗證（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

import json
from datetime import date
import math
import re

from ai.client import call_ai, parse_ai_json
from logic.task_ops import CATEGORIES

# AI 一次回傳的任務數上限：只用來防止回應異常，不限制專題要拆幾個（spec 5.4）
MAX_AI_TASKS = 30


# 工時的估計原則：拆任務、估工時與任務對話共用（spec 5.3）。
# 不寫死「誰來做」或固定標準，讓 AI 依專題描述與附件判斷份量與品質。
HOURS_RULES = (
    "工時是負責的人完成這個任務實際需要投入的小時數。"
    "請依專題描述與附件判斷這個專題的性質、份量與要求的品質來估，不要套用固定的標準；"
    "也不要為了用滿大家的可用時間而把工時估高。"
    "專題期間的長短也是判斷份量的參考：只有幾天或一兩週的專題，任務與總工時通常不會太多；"
    "但期間長不一定代表份量大，可能只是比較早開始，仍要以專題描述與要求為主。"
    "以 0.5 為單位，最少 0.5；超過 20 小時的任務請拆成較小的任務。"
)


def _task_label(task):
    """（內部用）提示詞裡的現有任務：字串直接用；dict 寫成「名稱（3 小時）」或「名稱（待估）」。"""
    if isinstance(task, dict):
        hours = task.get("est_hours")
        hours_text = "待估" if hours is None else f"{hours:g} 小時"
        return f"{task.get('title', '')}（{hours_text}）"
    return str(task)


def build_task_prompt(
    description,
    deadline,
    member_count,
    weeks,
    skill_counts,
    existing_titles,
    attachment_text,
    mode,
    start=None,
):
    """組出任務拆解的提示詞（spec 5.3）。
    輸入：專題描述、截止日、人數、週數（距今）、擅長分布、現有任務（名稱 str 或含 title、est_hours 的 dict）、附件文字、模式、
          start 起始日 str（有給時寫出整個專題期間的天數，讓 AI 參考期間長短判斷份量）
    輸出：提示詞 str
    """
    period = f"截止日 {deadline}，距今約 {weeks} 週"
    try:
        days = (date.fromisoformat(deadline) - date.fromisoformat(start)).days + 1
        if days > 0:
            period = f"專題期間 {start} 到 {deadline}，共 {days} 天（距今約 {weeks} 週）"
    except (TypeError, ValueError):
        pass
    prompt_lines = [
        "請用繁體中文回答。",
        "你是協助小組規劃專題分工的助理。",
        f"這個專題有 {member_count} 人，{period}。",
    ]
    if skill_counts:
        skills = "、".join(
            f"{category} {count} 人" for category, count in skill_counts.items()
        )
        prompt_lines.append(f"組員擅長：{skills}")
    prompt_lines.append(
        "請先從專題描述與附件判斷這個專題的性質、規模與要求（例如成果形式、作業規格），再據此規劃。"
    )
    if mode == "add":
        prompt_lines.append(
            "目前已有下列任務："
            + "、".join(_task_label(task) for task in existing_titles)
            + "。請只補上完成這個專題必要、而且現有任務都沒有涵蓋的工作，不要為了補而補，也不要重複已有的任務；"
            "新任務的工時請與已有任務的尺度一致。現有任務已經足夠時，tasks 回傳空的 list。"
        )
    else:
        prompt_lines.extend(
            [
                "請把專題拆成具體的任務，讓組長方便分配、組員方便協作：",
                "- 每個任務是一份可以交給一個人獨立完成、有明確成果的工作，負責的人清楚自己要交出什麼。",
                "- 同一份成果的前後步驟（例如設計問卷、發放、分析）放在同一個任務，不要拆成零碎的小步驟；"
                "份量大到一個人來不及完成，或可以分給不同人同時進行時才拆開，"
                "並依可以平行進行的部分拆（例如書面報告依章節、程式依功能）。",
                "- 任務之間盡量沒有先後順序，讓大家可以同時開始：依章節或主題拆，"
                "每個人負責的部分從查資料、撰寫到排版、做自己那幾頁簡報都放在同一個任務（格式事先講好，各自照著做）；"
                "不要另外列出要等別人做完才能開始的任務（例如最後統整、整份報告排版、格式校對、整份簡報製作）。",
                "- 任務的數量與大小依專題的規模、要求與人數決定，不要為了湊數拆細，也不要把應該分開的工作塞在同一個任務；"
                "每個任務以 2–8 小時為宜，任務數通常是人數的 2–3 倍，分配時才排得平均。"
                "不同的章節或主題不要合併成一個任務（例如「現況與工具實測」應該是兩個任務）。",
                "- 每個人都要一起做的事（例如全員上台、全員排練）只列一個任務，工時填一個人要花的時間，"
                "名稱不必寫「全員」，並加上 \"all_members\": true；程式會自動複製給每個人。",
            ]
        )
    prompt_lines.extend(
        [
            "每個任務請估計工時並選一個類型：",
            "- 工時：" + HOURS_RULES,
            "- 類型：從「" + "、".join(CATEGORIES) + "」選最接近的一個。",
            "",
            "只回傳 JSON，不要任何說明文字，格式如下：",
            '{"tasks": [{"title": "任務名稱，30 字以內", "est_hours": 3, "category": "資料蒐集"},'
            ' {"title": "上台報告", "est_hours": 1, "category": "上台報告", "all_members": true}]}',
            "",
            "專題描述：",
            description,
        ]
    )
    if attachment_text:
        prompt_lines.extend(["", "附件內容：", attachment_text])
    return "\n".join(prompt_lines)


def _parse_hours(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        if not match:
            return None
        number = float(match.group())
    else:
        return None
    if not math.isfinite(number) or number < 0.5:
        return None
    number = min(20.0, number)
    return math.floor(number * 2 + 0.5) / 2


def normalize_task(task):
    """寬鬆解析並清理單一任務（spec 5.4）。
    輸入：task 單一任務 dict
    輸出：(清理後的任務 dict 或 None, 訊息 str)
    """
    if not isinstance(task, dict):
        return None, "任務格式錯誤"
    title = task.get("title")
    if not isinstance(title, str) or not title.strip():
        return None, "任務名稱不合法"
    hours = task.get(
        "est_hours",
        task.get("hours", task.get("estimated_hours")),
    )
    normalized_hours = _parse_hours(hours)
    if normalized_hours is None:
        return None, "估計工時不合法"
    category = task.get("category")
    normalized = {
        "title": title.strip()[:30],
        "est_hours": normalized_hours,
        "category": category if category in CATEGORIES else None,
    }
    # 每個人都要做的任務：AI 標 all_members，畫面套用時自動「全員參與」（spec 5.4）
    if task.get("all_members") is True or str(task.get("all_members")).lower() == "true":
        normalized["all_members"] = True
    return normalized, ""


def _error_message(error_kind, action="手動輸入"):
    messages = {
        "no_key": "還沒設定 AI 金鑰，請見 README 的「AI 設定」，或改用手動輸入",
        "quota": "AI 免費額度暫時用完，請過一分鐘再試，或改用手動輸入",
        "timeout": "AI 回應太久，請稍後再試，或改用手動輸入",
        "error": "AI 沒有回應，請手動新增任務或稍後再試",
    }
    message = messages.get(error_kind, messages["error"])
    if action != "手動輸入":
        if error_kind == "no_key":
            message = message.replace("改用手動輸入", action)
        elif error_kind in ("quota", "timeout"):
            message = message.replace("改用手動輸入", action)
        else:
            message = message.replace("手動新增任務", action)
    return message


def split_tasks_with_ai(
    description,
    deadline,
    member_count,
    weeks,
    skill_counts,
    existing_titles,
    attachment_text,
    images,
    mode,
    start=None,
):
    """請 AI 拆任務並逐項驗證（spec 5.3、5.4）。
    輸入：專題背景、擅長分布、現有任務、附件、圖片、拆解模式與起始日（沒給時只寫截止日）
    輸出：(合法任務 list[dict], 提示訊息 list[str])
    """
    prompt = build_task_prompt(
        description,
        deadline,
        member_count,
        weeks,
        skill_counts,
        existing_titles,
        attachment_text,
        mode,
        start,
    )
    response, error_kind = call_ai(
        prompt,
        images=images,
        timeout=30 if attachment_text or images else 15,
    )
    if not response:
        return [], [_error_message(error_kind)]
    response_data = parse_ai_json(response)

    if isinstance(response_data, list):
        response_tasks = response_data
    elif isinstance(response_data, dict) and isinstance(
        response_data.get("tasks"), list
    ):
        response_tasks = response_data["tasks"]
    else:
        response_tasks = None
    if response_tasks is None:
        return [], ["AI 的回應看不懂，請手動新增任務或再試一次"]
    if not response_tasks and mode == "add":
        return [], ["AI 認為目前沒有需要補充的任務"]

    valid_tasks = []
    invalid_count = 0
    # 補充模式：和現有任務同名的不再加入，避免同一個任務出現兩次；
    # 「全員參與」的複本名稱多了「（全員）」，比對時去掉，AI 再列一次上台報告才不會又複製一輪
    existing_keys = {
        str(task.get("title", "") if isinstance(task, dict) else task).strip().removesuffix("（全員）").casefold()
        for task in existing_titles
    } if mode == "add" else set()
    seen_titles = set(existing_keys)
    for task in response_tasks:
        normalized_task, _ = normalize_task(task)
        if normalized_task is None:
            invalid_count += 1
            continue
        normalized_task["category"] = normalized_task.get("category")
        title_key = normalized_task["title"].casefold()
        if title_key in seen_titles:
            continue
        seen_titles.add(title_key)
        valid_tasks.append(normalized_task)

    if not valid_tasks:
        if mode == "add" and not invalid_count:
            return [], ["AI 認為目前沒有需要補充的任務"]
        return [], ["AI 的回應看不懂，請手動新增任務或再試一次"]

    messages = []
    if len(valid_tasks) > MAX_AI_TASKS:
        messages.append(f"AI 給了 {len(valid_tasks)} 個任務，只保留前 {MAX_AI_TASKS} 個")
        valid_tasks = valid_tasks[:MAX_AI_TASKS]
    if invalid_count:
        messages.append(f"AI 回應有 {invalid_count} 個任務看不懂，已略過")
    return valid_tasks, messages


def explain_reassign_with_ai(before, after, metrics, names, titles=None):
    """請 AI 用白話說明重排原因（spec 4.7、5.3）。
    輸入：before、after 重排前後的分配 dict（任務 id → 組員 id）；metrics 指標 dict；
          names 組員 id → 姓名 dict；titles 任務 id → 名稱 dict（沒給時用任務 id）
    輸出：白話說明 str；失敗回傳空字串
    """
    if not isinstance(before, dict) or not isinstance(after, dict):
        return ""
    if not isinstance(metrics, dict) or not isinstance(names, dict):
        return ""
    before_metrics = metrics.get("before")
    after_metrics = metrics.get("after")
    if not isinstance(before_metrics, dict) or not isinstance(after_metrics, dict):
        return ""
    for snapshot in (before_metrics, after_metrics):
        if not isinstance(snapshot.get("rates"), dict) or not isinstance(snapshot.get("overload"), list):
            return ""
    titles = titles if isinstance(titles, dict) else {}

    def assignee_label(member_id):
        return "未指派" if member_id is None else names.get(member_id, member_id)

    task_ids = list(dict.fromkeys([*before, *after]))
    changes = [
        {
            "任務": titles.get(task_id, task_id),
            "原本": assignee_label(before.get(task_id)),
            "改為": assignee_label(after.get(task_id)),
        }
        for task_id in task_ids
        if before.get(task_id) != after.get(task_id)
    ]
    if not changes:
        return ""

    def summarize(snapshot):
        # 只送負載率與超載名單：說明要白話，不用標準差、Gini 等專有名詞
        summary = {
            "每人負載率": {
                names.get(member_id, member_id): round(rate, 2)
                for member_id, rate in snapshot["rates"].items()
            },
            "超過 1 的組員": [names.get(member_id, member_id) for member_id in snapshot["overload"]],
        }
        # 剩下時間為 0 的人算不出負載率，另外列出，免得說明時漏掉
        no_time = snapshot.get("no_time")
        if isinstance(no_time, list) and no_time:
            summary["剩下沒有時間、但還有任務的組員"] = [names.get(member_id, member_id) for member_id in no_time]
        return summary

    details = {
        "換人的任務": changes,
        "換之前": summarize(before_metrics),
        "換之後": summarize(after_metrics),
    }
    prompt = "\n".join(
        [
            "請用繁體中文回答。",
            "你是協助小組分工的助理。專題進行中，程式依每個人剩下的時間，把部分未開始的任務換給別人。",
            "請用 2 到 3 句白話向組長說明：換了哪些任務、為什麼這樣換、換完後大家做不做得完。",
            "- 負載率＝剩下要做的工時 ÷ 剩下的可用時間，超過 1 代表做不完。",
            "- 只根據下面的資料說明，不要臆測任務內容，也不要自己算新的數字。",
            "- 不要排名，也不要評論誰比較忙、誰比較閒。",
            "- 換完後如果還有人超過 1，或有人剩下沒有時間卻還有任務，要如實說明。",
            "",
            "只回傳 JSON，格式為：{\"explanation\": \"說明文字\"}",
            "資料：",
            json.dumps(details, ensure_ascii=False, allow_nan=False),
        ]
    )
    response, _ = call_ai(prompt)
    if not response:
        return ""
    result = parse_ai_json(response)
    if not isinstance(result, dict):
        return ""
    explanation = result.get("explanation")
    if not isinstance(explanation, str) or not explanation.strip():
        return ""
    return explanation.strip()


def estimate_hours_with_ai(description, titles, context="", attachment_text=""):
    """請 AI 估計只有名稱的任務工時（spec 5.3）。
    輸入：description 專題描述 str；titles 待估任務名稱 list；
          context 專題背景 str（build_chat_context，含組員與已有工時的任務；空字串時只用描述）；
          attachment_text 分頁 1 上傳檔案的文字 str
    輸出：(dict：名稱 → 工時, 提示訊息 list)
    """
    lines = [
        "請用繁體中文回答。",
        "你是協助小組規劃專題分工的助理。請估計下面「待估任務」每一個的工時。",
        HOURS_RULES,
        "專題背景裡已經有工時的任務，代表這一組的估計尺度，新的估計請與它們一致。",
        "",
        "只回傳 JSON，不要任何說明文字，格式如下（任務名稱要和下面列出的完全相同）：",
        '{"hours": {"任務名稱": 3}}',
        "",
    ]
    if context:
        lines.extend(["專題背景：", context])
    else:
        lines.append(f"專題描述：{description}")
    if attachment_text:
        lines.extend(["", "附件內容：", attachment_text])
    lines.extend(["", "待估任務：", *(f"- {title}" for title in titles)])
    prompt = "\n".join(lines)
    response, error_kind = call_ai(prompt, timeout=30 if attachment_text else 15)
    if not response:
        return {}, [_error_message(error_kind, "手動填寫工時")]
    parsed = parse_ai_json(response)
    if not isinstance(parsed, dict):
        return {}, ["AI 的回應看不懂，請手動填寫工時或再試一次"]
    hours_by_title = parsed.get("hours", parsed)
    if not isinstance(hours_by_title, dict):
        return {}, ["AI 的回應看不懂，請手動填寫工時或再試一次"]
    results = {}
    title_set = set(titles)
    for title, value in hours_by_title.items():
        # AI 有時會在名稱前面加「- 」，去掉後再對應
        title = title.strip().lstrip("-").strip() if isinstance(title, str) else title
        if title not in title_set:
            continue
        normalized = _parse_hours(value)
        if normalized is not None:
            results[title] = normalized
    if not results:
        return {}, ["AI 的回應看不懂，請手動填寫工時或再試一次"]
    return results, []
