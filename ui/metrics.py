# 分頁 3 下半：圖表與指標（負責：C）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from ai.chat import chat_about_assignment
from logic.export import build_chat_context
from logic.fairness import (
    calc_assigned_hours,
    calc_load_rates,
    calc_progress,
    calc_time_share,
    calc_total_burden,
    calc_work_share,
    estimate_bias,
    find_overload,
    format_load_formula,
    gini,
    max_min_ratio,
    std_dev,
    summarize_fairness,
)
from ui.state import update_tasks


def _queue_metrics_message():
    message = st.session_state.get("metrics_chat_input")
    if message and not st.session_state.get("metrics_ai_running", False):
        st.session_state["metrics_pending_message"] = message
        st.session_state["metrics_ai_running"] = True


def _apply_pending_changes():
    changes = st.session_state.get("metrics_pending_changes", {})
    if not changes:
        return

    members = st.session_state["members"]
    names = {member["id"]: member["name"] for member in members}
    new_tasks = []
    applied_changes = []
    for task in st.session_state["tasks"]:
        updated_task = dict(task)
        member_id = changes.get(task.get("id"))
        if member_id is not None and task.get("status") != "done":
            updated_task["assignee"] = member_id
            updated_task["locked"] = True
            applied_changes.append(
                f"{task.get('title', task['id'])} → {names.get(member_id, member_id)}"
            )
        new_tasks.append(updated_task)

    if applied_changes:
        update_tasks(new_tasks, undo_label="AI 換人建議")
        history = st.session_state.setdefault("metrics_chat_history", [])
        history.append({
            "role": "user",
            "content": f"（組長已套用：{'、'.join(applied_changes)}）",
        })
    st.session_state.pop("metrics_pending_changes", None)


def _discard_pending_changes():
    history = st.session_state.setdefault("metrics_chat_history", [])
    history.append({
        "role": "user",
        "content": "（組長沒有套用這次的建議）",
    })
    st.session_state.pop("metrics_pending_changes", None)


def _clear_metrics_chat():
    st.session_state["metrics_chat_history"] = []
    st.session_state.pop("metrics_pending_changes", None)


def _format_hours(hours):
    return f"{hours:.1f}".rstrip("0").rstrip(".")


def _unfilled_ids(members):
    """（內部用）參與中但沒填每週時數的組員 id：可用時間是估計值，不判斷是否超過（spec 4.4）。"""
    return {
        member["id"] for member in members
        if member.get("active", True) and member.get("weekly_hours") is None
    }


def _filled_overload(rates, members):
    """（內部用）超過可用時間的組員，只算有填每週時數的人（spec 4.4）。"""
    unfilled = _unfilled_ids(members)
    return [member_id for member_id in find_overload(rates) if member_id not in unfilled]


def _summary_text(hours, capacities, overload, names, members, estimated_note):
    """（內部用）白話總結；全組都沒填時數時不判斷做不做得完，請大家先填時間（spec 4.4）。"""
    active = [member for member in members if member.get("active", True)]
    if hours and active and len(_unfilled_ids(members)) == len(active):
        low, high = min(hours.values()), max(hours.values())
        spread = _format_hours(low) if low == high else f"{_format_hours(low)}–{_format_hours(high)}"
        return (f"每人分到約 {spread} 小時；大家還沒填可用時間，"
                "到「可用時間」分頁填寫後才能判斷做不做得完")
    return summarize_fairness(hours, capacities, overload, names) + estimated_note


def _estimated_hours_note(members):
    if any(
        member.get("active", True) and member.get("weekly_hours") is None
        for member in members
    ):
        return "（時數是估計值）"
    return ""


def _tasks_with_changes(tasks, changes):
    updated_tasks = []
    for task in tasks:
        updated_task = dict(task)
        member_id = changes.get(task.get("id"))
        if member_id is not None and task.get("status") != "done":
            updated_task["assignee"] = member_id
        updated_tasks.append(updated_task)
    return updated_tasks


def _show_pending_effects(changes, tasks, members, capacities, names, estimated_note):
    proposed_tasks = _tasks_with_changes(tasks, changes)
    current_rates = calc_load_rates(tasks, capacities)
    proposed_rates = calc_load_rates(proposed_tasks, capacities)
    current_hours = calc_assigned_hours(tasks, capacities)
    proposed_hours = calc_assigned_hours(proposed_tasks, capacities)
    current_overload = _filled_overload(current_rates, members)
    proposed_overload = _filled_overload(proposed_rates, members)

    st.markdown("**套用後的效果**")
    task_by_id = {task.get("id"): task for task in tasks}
    for task_id, member_id in changes.items():
        task = task_by_id.get(task_id)
        if task is None:
            continue
        old_member = names.get(task.get("assignee"), task.get("assignee") or "未指派")
        new_member = names.get(member_id, member_id)
        st.write(f"{task.get('title', task_id)}：{old_member} → {new_member}")

    st.write(
        "套用前："
        + _summary_text(current_hours, capacities, current_overload, names, members, estimated_note)
    )
    st.write(
        "套用後："
        + _summary_text(proposed_hours, capacities, proposed_overload, names, members, estimated_note)
    )

    for member in members:
        member_id = member["id"]
        if capacities.get(member_id, 0) <= 0:
            total_text = "未參與"
            rate_text = "未參與"
        else:
            before_hours = _format_hours(current_hours.get(member_id, 0))
            after_hours = _format_hours(proposed_hours.get(member_id, 0))
            total_text = f"{before_hours} → {after_hours} 小時"
            before_rate = f"{current_rates.get(member_id, 0):.2f}"
            after_rate = f"{proposed_rates.get(member_id, 0):.2f}"
            rate_text = f"{before_rate} → {after_rate}"
        st.write(
            f"**{member['name']}**：總工時 {total_text}；負載率 {rate_text}"
        )

    if proposed_overload:
        overloaded_names = "、".join(
            names.get(member_id, member_id)
            for member_id in names
            if member_id in proposed_overload
        )
        st.warning(f"套用後仍有人超載：{overloaded_names}")

    apply_column, discard_column = st.columns(2)
    disabled = (
        not st.session_state.get("settings", {}).get("ai_enabled", False)
        or st.session_state.get("metrics_ai_running", False)
    )
    apply_column.button(
        "套用",
        key="metrics_apply_changes",
        type="primary",
        on_click=_apply_pending_changes,
        disabled=disabled,
        width="stretch",
    )
    discard_column.button(
        "不要",
        key="metrics_discard_changes",
        on_click=_discard_pending_changes,
        disabled=disabled,
        width="stretch",
    )


def _render_metrics_chat(project, members, tasks, capacities, names, estimated_note):
    st.session_state.setdefault("metrics_chat_history", [])
    with st.expander("問 AI 對分工的意見", key="metrics_chat_expander"):
        history = st.session_state["metrics_chat_history"]
        for entry in history:
            with st.chat_message(entry["role"]):
                st.markdown(entry["content"])

        settings = st.session_state["settings"]
        ai_enabled = settings.get("ai_enabled", False)
        if not ai_enabled:
            st.info("AI 功能已關閉")

        running = st.session_state.get("metrics_ai_running", False)
        st.chat_input(
            "詢問分工或請 AI 提出換人建議",
            key="metrics_chat_input",
            on_submit=_queue_metrics_message,
            disabled=not ai_enabled or running,
        )

        changes = st.session_state.get("metrics_pending_changes")
        if changes:
            _show_pending_effects(
                changes, tasks, members, capacities, names, estimated_note
            )

        st.button(
            "清除對話",
            key="metrics_clear_chat",
            on_click=_clear_metrics_chat,
            disabled=running,
        )

        message = st.session_state.get("metrics_pending_message")
        if message:
            history = st.session_state["metrics_chat_history"]
            history.append({"role": "user", "content": message})
            previous_history = history[:-1]
            context = build_chat_context(
                project, members, tasks, capacities, date.today().isoformat()
            )
            try:
                with st.spinner("AI 處理中…"):
                    reply, changes = chat_about_assignment(
                        previous_history, context, message, tasks, members
                    )
            finally:
                st.session_state["metrics_ai_running"] = False
                st.session_state.pop("metrics_pending_message", None)

            history.append({"role": "assistant", "content": reply})
            if changes:
                st.session_state["metrics_pending_changes"] = dict(changes)
            st.rerun()


def render_metrics_section():
    """畫出分頁 3 下半的公平指標與分工意見（spec 3.1、4.4、5.3）。
    輸入：無（從 st.session_state 讀資料）
    輸出：無
    """
    members = st.session_state["members"]
    tasks = st.session_state["tasks"]
    capacities = st.session_state["capacities"]
    project = st.session_state["project"]

    st.subheader("公平指標")
    if not capacities:
        st.info("請先到上方按「分配」，計算每位組員的可用工時。")
        return

    rates = calc_load_rates(tasks, capacities)
    assigned_hours = calc_assigned_hours(tasks, capacities)
    member_progress, team_progress = calc_progress(tasks)
    participating_tasks = [
        task for task in tasks if task.get("assignee") in assigned_hours
    ]
    work_shares = calc_work_share(participating_tasks)
    time_shares = calc_time_share(capacities)
    # 沒填時數的人可用時間是估計值，不判斷是否超過（spec 4.4）
    overloaded_member_ids = _filled_overload(rates, members)
    unfilled_ids = _unfilled_ids(members)
    names = {member["id"]: member["name"] for member in members}
    estimated_note = _estimated_hours_note(members)

    st.write(_summary_text(
        assigned_hours, capacities, overloaded_member_ids, names, members, estimated_note
    ))
    st.caption(
        "每人的總工時盡量接近；負載率＝分到的工時 ÷ 有空的工時，"
        "超過 1 代表做不完"
    )

    chart_rows = []
    for member in members:
        member_id = member["id"]
        capacity = capacities.get(member_id, 0)
        unfilled = member_id in unfilled_ids
        chart_rows.append({
            "組員": (f"{member['name']}\n未參與" if capacity <= 0
                     else f"{member['name']}\n時數未填" if unfilled else member["name"]),
            # 沒填時數的人可用工時是估計值，不畫可用時間的紅線（spec 4.4）
            "已填": not unfilled,
            "分配工時": assigned_hours.get(member_id, 0),
            "可用工時": capacity,
            "可用標籤": (
                f"可用 {_format_hours(capacity)} 小時"
                if capacity > 0
                else "未參與"
            ),
        })

    if chart_rows:
        chart_data = pd.DataFrame(chart_rows)
        axis_max = max(
            1,
            max(
                max(assigned_hours.values(), default=0),
                max(capacities.values(), default=0),
            ) * 1.1,
        )
        y_scale = alt.Scale(domain=[0, axis_max])
        bars = alt.Chart(chart_data).mark_bar().encode(
            x=alt.X("組員:N", sort=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y(
                "分配工時:Q",
                scale=y_scale,
                axis=alt.Axis(title="工時（小時）"),
            ),
            tooltip=["組員:N", "分配工時:Q", "可用工時:Q"],
        )
        # 紅線與標籤只畫有填時數的人
        mark_data = chart_data[chart_data["已填"]]
        capacity_marks = alt.Chart(mark_data).mark_tick(
            color="#a83232", thickness=3, size=20
        ).encode(
            x=alt.X("組員:N", sort=None),
            y=alt.Y("可用工時:Q", scale=y_scale),
            tooltip=["組員:N", "可用工時:Q"],
        )
        capacity_labels = alt.Chart(mark_data).mark_text(
            align="left", dx=5, dy=-6, color="#8c2d2d", size=10
        ).encode(
            x=alt.X("組員:N", sort=None),
            y=alt.Y("可用工時:Q", scale=y_scale),
            text="可用標籤:N",
        )
        chart = alt.layer(bars, capacity_marks, capacity_labels).properties(
            width="container"
        )
        st.altair_chart(chart)

    for member in members:
        member_id = member["id"]
        member_name = member["name"]
        capacity = capacities.get(member_id, 0)
        assigned_task_count = 0
        for task in tasks:
            if task.get("assignee") == member_id:
                assigned_task_count += 1

        # 算式最後就是負載率，不再另外重複寫一次
        if capacity <= 0:
            load_text = "未參與（沒有可用時間）"
            time_text = "未參與"
            member_hours_text = "未參與"
        else:
            member_hours = assigned_hours.get(member_id, 0)
            load_text = format_load_formula(member_hours, capacity)
            if member_id in unfilled_ids:
                # 可用工時是估計值，負載率與時間佔比沒有意義（spec 4.4）
                load_text = f"分到 {_format_hours(member_hours)} 小時（時數未填，不計負載率）"
            time_text = f"{time_shares.get(member_id, 0) * 100:.0f}%"
            member_hours_text = f"{_format_hours(member_hours)} 小時"
        work_text = f"{work_shares.get(member_id, 0) * 100:.0f}%"
        share_text = f"工作量佔比 {work_text}"
        if member_id not in unfilled_ids:
            share_text += f" ／時間佔比 {time_text}"
        st.write(f"**{member_name}**：{load_text}；{share_text}")

        if capacity > 0 and assigned_task_count == 0:
            st.info(f"{member_name}目前沒有分到任務")

    if team_progress is None:
        st.metric("全組完成率", "—")
    else:
        st.metric("全組完成率", f"{team_progress:.1%}")

    for member_id in overloaded_member_ids:
        member_name = names.get(member_id, member_id)
        st.warning(f"{member_name}：超過可用時間{estimated_note}")

    total_task_hours = sum(
        task["est_hours"] for task in tasks if task.get("est_hours") is not None
    )
    total_capacity = sum(capacities.values())
    # 全組都沒填時數時，可用時間全是估計值，不提示還差多少
    if total_task_hours > total_capacity and len(unfilled_ids) < sum(
        1 for member in members if member.get("active", True)
    ):
        shortfall = total_task_hours - total_capacity
        st.info(
            f"還差 {_format_hours(shortfall)} 小時：延後截止日、刪減任務或請大家增加時間"
        )

    largest_capacity = max(capacities.values(), default=0)
    for task in tasks:
        estimated_hours = task.get("est_hours")
        if estimated_hours is not None and estimated_hours > largest_capacity:
            st.info(
                f"「{task['title']}」比任何人的可用時間都多，建議拆給多人"
            )

    ratio = max_min_ratio(assigned_hours)
    member_biases = estimate_bias(tasks)
    with st.expander("詳細數據"):
        detail_column_1, detail_column_2 = st.columns(2)
        if ratio is None:
            detail_column_1.metric("最大最小比", "—")
            detail_column_1.caption("有組員分配工時為 0，無法計算最大最小比。")
        else:
            detail_column_1.metric("最大最小比", f"{ratio:.2f}")
            detail_column_1.caption(f"最高分配工時是最低的 {ratio:.2f} 倍")
        detail_column_2.metric("標準差", f"{std_dev(assigned_hours):.2f}")
        detail_column_2.metric("Gini", f"{gini(assigned_hours):.2f}")

        for member in members:
            member_id = member["id"]
            capacity = capacities.get(member_id, 0)
            assigned_task_count = 0
            for task in tasks:
                if task.get("assignee") == member_id:
                    assigned_task_count += 1

            if capacity <= 0:
                member_hours_text = "未參與"
            else:
                member_hours_text = (
                    f"{_format_hours(assigned_hours.get(member_id, 0))} 小時"
                )
            progress = member_progress.get(member_id)
            progress_text = "—" if progress is None else f"{progress:.1%}"
            bias = member_biases.get(member_id)
            if bias is None:
                bias_text = "實際工時：尚無紀錄"
            else:
                percent = (bias - 1) * 100
                rounded_percent = f"{abs(percent):.0f}"
                if rounded_percent == "0":
                    bias_text = "實際工時：與估計相近"
                elif bias > 1:
                    bias_text = f"實際工時：過去平均多花 {rounded_percent}%"
                else:
                    bias_text = f"實際工時：過去平均少花 {rounded_percent}%"
            st.write(
                f"**{member['name']}**：可用工時 {_format_hours(capacity)} 小時；"
                f"分配工時 {member_hours_text}；任務數 {assigned_task_count}；"
                f"完成率 {progress_text}；{bias_text}"
            )

    _render_metrics_chat(project, members, tasks, capacities, names, estimated_note)
