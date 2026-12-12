# 分頁 3「追進度」：落後判定、總負擔、最少變動重排（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
from datetime import date

import pandas as pd
import streamlit as st

from ai.tasks import explain_reassign_with_ai
from logic.capacity import calc_capacity, effective_hours
from logic.export import format_week, is_in_progress
from logic.fairness import (
    calc_assigned_hours, calc_load_rates, calc_total_burden, estimate_bias, find_overload, gini, max_min_ratio, std_dev,
)
from logic.planner import reassign_unfinished
from ui.state import update_tasks


def render_reassign_section():
    """專題進行中時，在分頁 3 最上方畫出追進度區塊（spec 3.1、4.7）；其他時候不顯示。
    輸入：無（從 st.session_state 讀資料）
    輸出：無
    """
    project = st.session_state["project"]
    tasks = st.session_state["tasks"]
    members = st.session_state["members"]
    today = date.today().isoformat()
    if not members or not is_in_progress(project, tasks, today):
        return

    # 可以收合：第 2 週回來想直接看指派表或公平指標時，不必往下捲過整段追進度（spec 3.1）
    week = format_week(project["start"], project["deadline"], today)
    with st.expander(f"**追進度：{week}**", expanded=True, key="reassign_expander"):
        st.caption("在下方指派表更新狀態與實際工時，這裡會跟著改變。"
                   "要直接看指派表或公平指標，可以收起這一段，或用這兩個連結："
                   "[指派表](#assign-anchor)｜[公平指標](#metrics-anchor)")
        if st.session_state.pop("reassign_adopted", False):
            st.success("已採用重排建議")

        # 補好有效時數（沒填的人用估計值，spec 4.2），R_i 用今天到截止日，C_i 用整段期間（spec 4.7）
        hours = effective_hours(members, tasks, project["start"], project["deadline"])
        filled_members = [{**member, "weekly_hours": hours[member["id"]]} for member in members]
        remaining = {
            member["id"]: calc_capacity(member, today, project["deadline"]) for member in filled_members
        }
        _render_behind_check(tasks, remaining)
        _render_member_table(tasks, members, remaining)
        _render_bias_warning(tasks, members, remaining)

        # 過去常低估的人，接手時以「剩下的時間 ÷ 低估比例」計算，免得重排把工作移給最可能做不完的人（spec 4.7）
        bias = estimate_bias(tasks)
        planning_members = [
            {**member, "weekly_hours": member["weekly_hours"] / bias[member["id"]]}
            if bias.get(member["id"], 1) > 1 else member
            for member in filled_members
        ]
        suggestion = reassign_unfinished(tasks, planning_members, project["start"], today, project["deadline"])
        if suggestion:
            _render_suggestion(tasks, members, remaining, suggestion)
        else:
            _render_no_suggestion(tasks, members, remaining)


# ---------- 以下是本檔內部用的小函式 ----------

def _remaining_work(tasks):
    """（內部用）每人未完成任務（進行中＋未開始）的工時 r_i；待估任務不計。"""
    work = {}
    for task in tasks:
        if task.get("assignee") and task.get("status") != "done" and task.get("est_hours") is not None:
            work[task["assignee"]] = work.get(task["assignee"], 0) + task["est_hours"]
    return work


def _render_behind_check(tasks, remaining):
    """（內部用）落後判定（spec 4.7）：剩下的任務工時（含未指派）÷ 大家剩下的時間 > 1。"""
    left = sum(
        task["est_hours"] for task in tasks
        if task.get("status") != "done" and task.get("est_hours") is not None
    )
    capacity = sum(remaining.values())
    work = _remaining_work(tasks)
    someone_short = any(hours > remaining.get(member_id, 0) for member_id, hours in work.items())
    if left > capacity:
        st.warning(
            f"進度落後：剩下的任務共 {left:g} 小時，大家剩下的時間約 {capacity:.1f} 小時，"
            f"剩下的時間還差 {left - capacity:.1f} 小時：延後截止日、刪減任務或請大家增加時間。"
        )
    elif someone_short:
        # 全組時間夠、但有人做不完：不寫「進度正常」，免得和下面的「做不完」互相矛盾
        st.warning(f"全組時間夠，但有人需要調整：剩下的任務共 {left:g} 小時，大家剩下的時間約 {capacity:.1f} 小時。")
    else:
        st.info(f"進度正常：剩下的任務共 {left:g} 小時，大家剩下的時間約 {capacity:.1f} 小時。")


def _render_member_table(tasks, members, remaining):
    """（內部用）每人剩下的工作、剩下的時間、夠不夠，以及整個專題的總負擔（spec 4.7）；依名單順序。"""
    work = _remaining_work(tasks)
    burden = calc_total_burden(tasks)
    rows = []
    for member in members:
        member_id = member["id"]
        left = work.get(member_id, 0)
        if not member.get("active", True) and left == 0:
            continue
        time_left = remaining.get(member_id, 0)
        if member_id in burden:
            burden_text = f"{burden[member_id]:g} 小時"
        else:
            burden_text = "—"
        row = {
            "組員": member["name"],
            "剩下的任務": f"{left:g} 小時",
            "剩下的時間": f"{time_left:.1f} 小時",
            # 沒填時數的人剩下的時間是估計值（spec 4.4）
            "夠不夠": ("做不完" if left > time_left else "夠") + ("（時數未填）" if member.get("weekly_hours") is None else ""),
        }
        # 總負擔由 C 的 calc_total_burden 計算；還沒有結果時不顯示這一欄
        if burden:
            row["整個專題的總負擔（小時）"] = burden_text
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    if burden:
        st.caption("總負擔＝已完成的實際工時＋未完成的估計工時；前面多做的人，後面就少分。")


def _render_bias_warning(tasks, members, remaining):
    """（內部用）低估提醒（spec 4.7）：組員過去已完成的任務平均多花時間時，
    把他剩下的工時乘上這個比例再比一次；照估計做得完、照過去經驗做不完時提醒。只提醒，不改任何數字。"""
    bias = estimate_bias(tasks)
    work = _remaining_work(tasks)
    for member in members:
        member_id = member["id"]
        ratio = bias.get(member_id)
        left = work.get(member_id, 0)
        if ratio is None or ratio <= 1 or left == 0:
            continue
        expected = left * ratio
        time_left = remaining.get(member_id, 0)
        if left <= time_left < expected:
            st.warning(
                f"{member['name']}過去完成的任務平均多花 {round((ratio - 1) * 100)}%，"
                f"照這個經驗，剩下的任務約需 {expected:.1f} 小時，超過他剩下的 {time_left:.1f} 小時，"
                "可能做不完。可以先問問他目前的進度，或把工時改成實際需要的時間。"
            )


def _apply(tasks, suggestion):
    """（內部用）把建議的負責人套到任務上，回傳新的 list，不改動原資料。"""
    return [{**task, "assignee": suggestion[task["id"]]} if task["id"] in suggestion else dict(task)
            for task in tasks]


def _render_suggestion(tasks, members, remaining, suggestion):
    """（內部用）列出最少變動重排要移動的任務、前後比較、「採用」與「AI 說明原因」。"""
    name_by_id = {member["id"]: member["name"] for member in members}
    after_tasks = _apply(tasks, suggestion)
    st.markdown(f"**建議調整 {len(suggestion)} 個任務**（只動未開始、未固定的任務）")
    rows = []
    for task in tasks:
        if task["id"] in suggestion:
            rows.append({
                "任務": task["title"],
                "工時": f"{task['est_hours']:g} 小時",
                "目前": name_by_id.get(task.get("assignee"), "未指派"),
                "建議": name_by_id.get(suggestion[task["id"]], ""),
            })
    st.dataframe(pd.DataFrame(rows), hide_index=True)

    before_work, after_work = _remaining_work(tasks), _remaining_work(after_tasks)
    before_total, after_total = calc_assigned_hours(tasks, remaining), calc_assigned_hours(after_tasks, remaining)
    compare = []
    for member in members:
        member_id = member["id"]
        if member_id not in before_work and member_id not in after_work:
            continue
        compare.append({
            "組員": member["name"],
            "剩下的任務（前 → 後）": f"{before_work.get(member_id, 0):g} → {after_work.get(member_id, 0):g} 小時",
            "剩下的時間": f"{remaining.get(member_id, 0):.1f} 小時",
            "整個專題分到的工時（前 → 後）": f"{before_total.get(member_id, 0):g} → {after_total.get(member_id, 0):g} 小時",
        })
    st.dataframe(pd.DataFrame(compare), hide_index=True)
    # 只能移一部分時，說清楚採用後誰還是做不完、差多少，免得以為採用後就沒問題（spec 4.7）
    still_short = [
        (member["name"], after_work[member["id"]] - remaining.get(member["id"], 0))
        for member in members
        if after_work.get(member["id"], 0) > remaining.get(member["id"], 0)
    ]
    if still_short:
        detail = "、".join(f"{name}還差 {gap:.1f} 小時" for name, gap in still_short)
        st.warning(f"採用後仍做不完：{detail}，其他人接不下剩下的任務。"
                   "可以延後截止日、刪減任務、請大家增加時間，或到「任務」分頁把大任務拆給多人。")

    adopt_column, explain_column, _ = st.columns([1, 1, 3])
    adopt_column.button("採用", type="primary", on_click=_adopt, args=(suggestion,), width="stretch")
    _render_ai_explanation(explain_column, tasks, after_tasks, remaining)


def _render_no_suggestion(tasks, members, remaining):
    """（內部用）沒有建議時：每個人都夠就說不用調整；有人做不完就說明原因與下一步（spec 4.7）。"""
    work = _remaining_work(tasks)
    name_by_id = {member["id"]: member["name"] for member in members}
    short = [member_id for member_id, left in work.items() if left > remaining.get(member_id, 0)]
    unassigned = [task for task in tasks if not task.get("assignee") and task.get("status") != "done"]
    if not short and not unassigned:
        st.success("每個人剩下的時間都夠做完自己的任務，不需要調整。")
        return
    if short:
        names = "、".join(name_by_id.get(member_id, member_id) for member_id in short)
        st.warning(
            f"{names}剩下的時間做不完自己的任務，但其他人也沒有足夠的時間可以接手。"
            "可以：延後截止日、刪減任務、請大家增加時間，或到「任務」分頁把大任務拆給多人。"
        )
    if unassigned:
        st.warning(f"還有 {len(unassigned)} 個未指派的任務沒有人有時間接手（或還沒有工時）。")


def _adopt(suggestion):
    """（內部用，按鈕回呼）採用建議：只改負責人，透過 update_tasks 寫回，可以返回上一步（spec 4.7）。"""
    update_tasks(_apply(st.session_state["tasks"], suggestion), undo_label="採用重排")
    st.session_state["reassign_adopted"] = True
    st.session_state.pop("reassign_explanation", None)


def _metrics(tasks, remaining):
    """（內部用）用剩下的工作與剩下的時間算指標，給 AI 說明原因引用（AI 只能引用這些數字）。"""
    unfinished = [task for task in tasks if task.get("status") != "done" and task.get("est_hours") is not None]
    rates = calc_load_rates(unfinished, remaining)
    # 剩下時間為 0 的人算不出負載率，另外列出，免得 AI 說明時漏掉他（例如請假到截止日）
    work = _remaining_work(tasks)
    no_time = [member_id for member_id, hours in remaining.items() if hours <= 0 and work.get(member_id, 0) > 0]
    return {
        "rates": rates,
        "no_time": no_time,
        "max_min_ratio": max_min_ratio(rates),
        "std_dev": std_dev(rates),
        "gini": gini(rates),
        "overload": find_overload(rates),
    }


def _render_ai_explanation(column, tasks, after_tasks, remaining):
    """（內部用）「AI 說明原因」：處理中停用按鈕，避免連按送出兩次（spec 3.1）。"""
    ai_enabled = st.session_state["settings"].get("ai_enabled", False)
    running = st.session_state.get("reassign_ai_running", False)
    column.button("AI 說明原因", disabled=not ai_enabled or running, width="stretch",
                  on_click=lambda: st.session_state.update({"reassign_ai_running": True}))
    if running:
        before = {task["id"]: task.get("assignee") for task in tasks}
        after = {task["id"]: task.get("assignee") for task in after_tasks}
        metrics = {"before": _metrics(tasks, remaining), "after": _metrics(after_tasks, remaining)}
        with st.spinner("AI 處理中…"):
            # 直接用組員姓名說明（spec 6 第 4 項；專案不做去識別化）
            names = {member["id"]: member["name"] for member in st.session_state["members"]}
            titles = {task["id"]: task["title"] for task in tasks}
            explanation = explain_reassign_with_ai(before, after, metrics, names, titles)
        st.session_state["reassign_ai_running"] = False
        st.session_state["reassign_explanation"] = explanation or "AI 暫時無法說明，請直接參考上方的前後比較。"
        # 按鈕在處理中時已經畫成停用，重跑一次才會恢復可按
        st.rerun()
    if st.session_state.get("reassign_explanation"):
        st.info(st.session_state["reassign_explanation"])
