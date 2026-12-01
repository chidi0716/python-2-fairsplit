# AI 拆任務與驗證（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
# 第二版空殼：explain_reassign_with_ai。

import json
import math
import re

from ai.client import call_ai, parse_ai_json
from logic.task_ops import CATEGORIES


def build_task_prompt(
    description,
    deadline,
    member_count,
    weeks,
    skill_counts,
    existing_titles,
    attachment_text,
    mode,
):
    """組出任務拆解的提示詞（spec 5.3）。
    輸入：專題描述、截止日、人數、週數、擅長分布、現有任務、附件文字、模式
    輸出：提示詞 str
    """
    prompt_lines = [
        "請用繁體中文回答。",
        f"你是大學課堂專題的專案助理。以下是一個 {member_count} 人小組的專題，",
        f"距離截止日 {deadline} 還有 {weeks} 週。",
    ]
    if skill_counts:
        skills = "、".join(
            f"{category} {count} 人" for category, count in skill_counts.items()
        )
        prompt_lines.append(f"組員擅長：{skills}")
    if mode == "add":
        prompt_lines.append(
            "目前已有下列任務："
            + "、".join(existing_titles)
            + "。請只補上還缺少的任務（最多 10 個），不要重複已有的任務。"
        )
        task_request = "請只補上還缺少的任務（最多 10 個），不要重複已有的任務。"
    else:
        task_request = "請把專題拆成 5 到 15 個任務"
    prompt_lines.extend(
        [
            task_request,
            "並估計每個任務需要的工作小時（0.5 到 20 之間，以 0.5 為單位），",
            "並從「資料蒐集、文書撰寫、簡報製作、上台報告、程式開發、美編設計、統整協調」選最接近的類型。",
            "",
            "只回傳 JSON，不要任何說明文字，格式如下：",
            '{"tasks": [{"title": "任務名稱，30 字以內", "est_hours": 3, "category": "資料蒐集"}]}',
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
    return {
        "title": title.strip()[:30],
        "est_hours": normalized_hours,
        "category": category if category in CATEGORIES else None,
    }, ""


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
):
    """請 AI 拆任務並逐項驗證（spec 5.3、5.4）。
    輸入：專題背景、擅長分布、現有任務、附件、圖片與拆解模式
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

    valid_tasks = []
    invalid_count = 0
    seen_titles = set()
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
        return [], ["AI 的回應看不懂，請手動新增任務或再試一次"]

    messages = []
    if len(valid_tasks) > 15:
        messages.append(f"AI 給了 {len(valid_tasks)} 個任務，只保留前 15 個")
        valid_tasks = valid_tasks[:15]
    if invalid_count:
        messages.append(f"AI 回應有 {invalid_count} 個任務看不懂，已略過")
    return valid_tasks, messages


def explain_reassign_with_ai(before, after, metrics, names):
    """請 AI 用白話說明重排原因（第二版）。
    輸入：before、after 重排前後的分配 dict；metrics 指標 dict
    輸出：白話說明 str
    """
    if not isinstance(before, dict) or not isinstance(after, dict):
        return ""
    if not isinstance(metrics, dict):
        return ""

    before_metrics = metrics.get("before")
    after_metrics = metrics.get("after")
    if not isinstance(before_metrics, dict) or not isinstance(after_metrics, dict):
        return ""

    if not isinstance(names, dict):
        return ""
    task_ids = list(dict.fromkeys([*before, *after]))
    member_ids = []
    for assignee in [*before.values(), *after.values()]:
        if assignee is not None and assignee not in member_ids:
            member_ids.append(assignee)
    for snapshot in (before_metrics, after_metrics):
        rates = snapshot.get("rates")
        overload = snapshot.get("overload")
        if not isinstance(rates, dict) or not isinstance(overload, list):
            return ""
        for member_id in [*rates, *overload]:
            if member_id not in member_ids:
                member_ids.append(member_id)
    def assignee_label(member_id):
        return "未指派" if member_id is None else names.get(member_id, member_id)

    changes = [
        {
            "任務": task_id,
            "重排前": assignee_label(before.get(task_id)),
            "重排後": assignee_label(after.get(task_id)),
        }
        for task_id in task_ids
        if before.get(task_id) != after.get(task_id)
    ]
    if not changes:
        return ""

    def summarize_metrics(snapshot):
        return {
            "各組員負載率": {
                names.get(member_id, member_id): round(rate, 3)
                for member_id, rate in snapshot["rates"].items()
            },
            "最大最小比": snapshot.get("max_min_ratio"),
            "標準差": round(snapshot["std_dev"], 3),
            "Gini": round(snapshot["gini"], 3),
            "超載組員": [
                names.get(member_id, member_id)
                for member_id in snapshot["overload"]
            ],
        }

    details = {
        "分配變更": changes,
        "指標比較": {
            "重排前": summarize_metrics(before_metrics),
            "重排後": summarize_metrics(after_metrics),
        },
    }
    prompt = "\n".join(
        [
            "請用繁體中文回答。",
            "你是 FairSplit 公平分工工具的助理。請簡短說明這次重排調整了什麼，以及負載率和公平指標有何變化。",
            "只根據提供的資料，不要臆測任務內容；若指標沒有改善，也要如實指出。",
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


def estimate_hours_with_ai(description, titles):
    """請 AI 估計只有名稱的任務工時（spec 5.3）。
    輸入：description 專題描述 str；titles 任務名稱 list
    輸出：(dict：名稱 → 工時, 提示訊息 list)
    """
    prompt = "\n".join(
        [
            "請用繁體中文回答。",
            "以下是一個大學課堂專題的部分任務，請估計每個任務需要的工作小時",
            "（0.5 到 20 之間，以 0.5 為單位）。",
            "",
            "只回傳 JSON，格式如下：",
            '{"hours": {"任務名稱": 3}}',
            "",
            f"專題描述：{description}",
            "任務：",
            *titles,
        ]
    )
    response, error_kind = call_ai(prompt)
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
        if title not in title_set:
            continue
        normalized = _parse_hours(value)
        if normalized is not None:
            results[title] = normalized
    if not results:
        return {}, ["AI 的回應看不懂，請手動填寫工時或再試一次"]
    return results, []
