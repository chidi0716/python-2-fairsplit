# 第二版：重排建議區塊（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
from datetime import date

import pandas as pd
import streamlit as st

from ai.tasks import explain_reassign_with_ai
from logic.capacity import calc_capacity
from logic.fairness import calc_load_rates, find_overload, gini, max_min_ratio, std_dev
from logic.planner import reassign_unfinished
from ui.state import update_tasks


def render_reassign_section():
    """畫出重排建議：建議重排、前後指標並排、採用（第二版）。
    輸入：無（從 st.session_state 讀資料）
    輸出：無
    """
    st.subheader("重排建議")
    if st.session_state.pop("reassign_adopted", False):
        st.success("已採用重排建議。")
    members = st.session_state["members"]
    tasks = st.session_state["tasks"]
    unfinished = [task for task in tasks if task.get("status") != "done"]
    if not members or not unfinished:
        st.info("目前沒有未完成的任務，不需要重排。")
        return

    today, deadline = _remaining_period(st.session_state["project"])
    if today is None:
        st.info("專題已經過了截止日，不提供重排建議。")
        return

    # 從今天算到截止日的剩餘可用工時（spec 第 6 節）
    remaining_capacities = {}
    for member in members:
        remaining_capacities[member["id"]] = calc_capacity(member, today, deadline)
    _render_behind_check(unfinished, remaining_capacities)

    suggestion = reassign_unfinished(tasks, members, today, deadline)
    if not suggestion:
        st.info("剩下的期間沒有人有可用工時，無法建議重排。")
        return

    after_tasks = _apply_suggestion(tasks, suggestion)
    changes = [task for task in tasks if suggestion.get(task["id"], task.get("assignee")) != task.get("assignee")]

    name_by_id = {member["id"]: member["name"] for member in members}
    # 重排前後的負載率與指標（只看未完成任務與剩餘可用工時）
    before_metrics = _metrics(_unfinished(tasks), remaining_capacities)
    after_metrics = _metrics(_unfinished(after_tasks), remaining_capacities)

    # 換了人卻沒有比較平均，就不建議調整（spec 第 6 節第 1 項）
    if changes and not _is_better(changes, before_metrics, after_metrics):
        changes = []
    caption = f"以 {today} 到 {deadline} 的可用工時重算，只調整未完成且未鎖定的任務。"
    if changes:
        st.caption(caption + "這是建議，按「採用」才會寫入。")
        _render_change_table(changes, suggestion, name_by_id)
    else:
        st.caption(caption)
        st.success("目前的分配已經夠平均，重排也不會更好，不需要調整。")

    _render_metrics_compare(members, before_metrics, after_metrics, name_by_id)

    if changes:
        st.button("採用", type="primary", on_click=_adopt, args=(suggestion,))
        _render_ai_explanation(tasks, after_tasks, before_metrics, after_metrics)


# ---------- 以下是本檔內部用的小函式 ----------

def _remaining_period(project):
    """（內部用）算出重排用的期間：今天（專題還沒開始時用起始日）到截止日。
    輸入：project 專題 dict
    輸出：(起點日期 str, 截止日 str)；已過截止日時回傳 (None, None)
    """
    start = date.fromisoformat(project["start"])
    deadline = date.fromisoformat(project["deadline"])
    today = max(date.today(), start)
    if today > deadline:
        return None, None
    return today.isoformat(), deadline.isoformat()


def _render_behind_check(unfinished, remaining_capacities):
    """（內部用）落後判定：剩餘任務工時 ÷ 剩餘可用工時 > 1 就是落後（spec 第 6 節）。
    輸入：unfinished 未完成任務 list；remaining_capacities 剩餘可用工時 dict
    輸出：無
    """
    remaining_hours = sum(task["est_hours"] for task in unfinished)
    remaining_capacity = sum(remaining_capacities.values())
    if remaining_capacity == 0:
        st.warning(f"剩餘任務 {remaining_hours:g} 小時，但剩下的期間沒有人有可用工時。")
        return
    ratio = remaining_hours / remaining_capacity
    text = (
        f"剩餘任務工時 ÷ 剩餘可用工時 = {remaining_hours:g} ÷ {remaining_capacity:.1f} = {ratio:.2f}"
    )
    if ratio > 1:
        st.warning("進度落後：" + text + "，剩下的時間不夠做完全部任務。")
    else:
        st.info("進度正常：" + text)


def _apply_suggestion(tasks, suggestion):
    """（內部用）把建議的負責人套到任務上，回傳新的 list，不改動原資料。
    輸入：tasks 任務 list；suggestion 建議 dict（任務 id → 組員 id）
    輸出：新的任務 list
    """
    new_tasks = []
    for task in tasks:
        new_task = dict(task)
        if task["id"] in suggestion:
            new_task["assignee"] = suggestion[task["id"]]
        new_tasks.append(new_task)
    return new_tasks


def _unfinished(tasks):
    """（內部用）只留下未完成的任務。
    輸入：tasks 任務 list
    輸出：未完成任務 list
    """
    return [task for task in tasks if task.get("status") != "done"]


def _metrics(tasks, capacities):
    """（內部用）用 C 的函式算負載率與公平指標。
    輸入：tasks 任務 list；capacities 可用工時 dict
    輸出：指標 dict
    """
    rates = calc_load_rates(tasks, capacities)
    return {
        "rates": rates,
        "max_min_ratio": max_min_ratio(rates),
        "std_dev": std_dev(rates),
        "gini": gini(rates),
        "overload": find_overload(rates),
    }


def _is_better(changes, before, after):
    """（內部用）判斷重排是否值得採用：有原本未指派的任務被指派、超載人數減少，
    或標準差（取到小數 2 位，和畫面一致）變小，三者之一成立就算。
    輸入：changes 會變動的任務 list；before、after 指標 dict
    輸出：bool
    """
    if any(task.get("assignee") is None for task in changes):
        return True
    if len(after["overload"]) < len(before["overload"]):
        return True
    return round(after["std_dev"], 2) < round(before["std_dev"], 2)


def _render_change_table(changes, suggestion, name_by_id):
    """（內部用）列出要換負責人的任務。
    輸入：changes 會變動的任務 list；suggestion 建議 dict；name_by_id 組員 id → 姓名
    輸出：無
    """
    rows = []
    for task in changes:
        rows.append({
            "任務": task["title"],
            "工時": task["est_hours"],
            "目前負責人": name_by_id.get(task.get("assignee"), "（未指派）"),
            "建議負責人": name_by_id.get(suggestion[task["id"]], ""),
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True)


def _render_metrics_compare(members, before, after, name_by_id):
    """（內部用）重排前後的負載率與指標並排；依組員名單順序，不排名（spec 4.4）。
    輸入：members 組員 list；before、after 指標 dict；name_by_id 組員 id → 姓名
    輸出：無
    """
    rows = []
    for member in members:
        member_id = member["id"]
        if member_id not in before["rates"]:
            rows.append({"組員": member["name"], "重排前負載率": "未參與分配", "重排後負載率": "未參與分配"})
            continue
        rows.append({
            "組員": member["name"],
            "重排前負載率": f"{before['rates'][member_id]:.2f}",
            "重排後負載率": f"{after['rates'][member_id]:.2f}",
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True)

    before_column, after_column = st.columns(2)
    for column, title, metrics in [(before_column, "重排前", before), (after_column, "重排後", after)]:
        ratio = metrics["max_min_ratio"]
        overload_names = [name_by_id[member_id] for member_id in metrics["overload"]]
        column.markdown(f"**{title}**")
        column.write(f"最大最小比：{'—' if ratio is None else f'{ratio:.2f}'}")
        column.write(f"標準差：{metrics['std_dev']:.2f}　Gini：{metrics['gini']:.2f}")
        column.write("超過可用時間：" + ("、".join(overload_names) if overload_names else "沒有"))


def _adopt(suggestion):
    """（內部用，按鈕回呼）採用建議：只改 assignee，透過 update_tasks 寫回（spec 15.2）。
    輸入：suggestion 建議 dict（任務 id → 組員 id）
    輸出：無
    """
    update_tasks(_apply_suggestion(st.session_state["tasks"], suggestion))
    st.session_state["reassign_adopted"] = True


def _render_ai_explanation(tasks, after_tasks, before_metrics, after_metrics):
    """（內部用）「AI 說明原因」按鈕：請 AI 用白話說明這次重排（spec 第 6 節第 4 項）。
    輸入：tasks、after_tasks 重排前後的任務 list；before_metrics、after_metrics 指標 dict
    輸出：無
    """
    ai_enabled = st.session_state["settings"].get("ai_enabled", False)
    if not st.button("AI 說明原因", disabled=not ai_enabled):
        return
    before = {task["id"]: task.get("assignee") for task in tasks}
    after = {task["id"]: task.get("assignee") for task in after_tasks}
    metrics = {"before": before_metrics, "after": after_metrics}
    explanation = explain_reassign_with_ai(before, after, metrics)
    if explanation:
        st.write(explanation)
    else:
        st.warning("AI 暫時無法說明，請直接參考上方的前後指標。")
