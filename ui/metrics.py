# 分頁 3 下半：圖表與指標（負責：C）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

import altair as alt
import pandas as pd
import streamlit as st

from logic.fairness import (
    calc_load_rates,
    calc_progress,
    find_overload,
    format_load_formula,
    gini,
    max_min_ratio,
    std_dev,
    estimate_bias,
)


def render_metrics_section():
    """畫出分頁 3 下半：負載率長條圖、算式與公平指標（spec 3.1、4.4）。
    輸入：無（從 st.session_state 讀資料）
    輸出：無
    """
    # 做什麼：讀取共用狀態並呈現公平指標；輸入：無；輸出：無。
    members = st.session_state["members"]
    tasks = st.session_state["tasks"]
    capacities = st.session_state["capacities"]

    st.subheader("公平指標")
    if not capacities:
        st.info("請先到上方按「分配」，計算每位組員的可用工時。")
        return

    rates = calc_load_rates(tasks, capacities)
    member_progress, team_progress = calc_progress(tasks)
    ratio = max_min_ratio(rates)
    overloaded_member_ids = find_overload(rates)
    name_by_id = {member["id"]: member["name"] for member in members}

    chart_rows = []
    for member in members:
        member_id = member["id"]
        capacity = capacities.get(member_id, 0)
        if capacity > 0:
            chart_rows.append({
                "組員": member["name"],
                "負載率": rates.get(member_id, 0),
            })
        else:
            chart_rows.append({
                "組員": member["name"],
                "負載率": None,
            })

    if chart_rows:
        chart_data = pd.DataFrame(chart_rows)
        chart = alt.Chart(chart_data).mark_bar().encode(
            x=alt.X("組員", sort=None, axis=alt.Axis(labelAngle=0)),
            y="負載率",
        ).properties(width="container")
        st.altair_chart(chart)
    else:
        st.info("目前沒有組員可顯示負載率。")

    for member in members:
        member_id = member["id"]
        member_name = member["name"]
        capacity = capacities.get(member_id, 0)
        assigned_hours = 0
        for task in tasks:
            if task.get("assignee") == member_id:
                assigned_hours += task.get("est_hours", 0)

        if capacity <= 0:
            st.write(f"**{member_name}**：未參與分配")
        else:
            load_rate = rates.get(member_id, 0)
            st.write(f"**{member_name}**：負載率 {load_rate:.2f}")
        st.caption(format_load_formula(assigned_hours, capacity))

    ratio_column, progress_column = st.columns(2)
    if ratio is None:
        ratio_column.metric("最大最小比", "—")
        ratio_column.caption("有組員負載率為 0，無法計算最大最小比。")
    else:
        ratio_column.metric("最大最小比", f"{ratio:.2f}")
        difference_percent = (ratio - 1) * 100
        ratio_column.caption(
            f"組內最高負載率約為最低負載率的 {ratio:.2f} 倍，差距約 {difference_percent:.0f}%。"
        )

    if team_progress is None:
        progress_column.metric("全組完成率", "—")
    else:
        progress_column.metric("全組完成率", f"{team_progress:.1%}")

    for member_id in overloaded_member_ids:
        member_name = name_by_id.get(member_id, member_id)
        st.warning(f"{member_name}：超過可用時間")

    member_biases = estimate_bias(tasks)
    with st.expander("詳細數據"):
        detail_column_1, detail_column_2 = st.columns(2)
        detail_column_1.metric("標準差", f"{std_dev(rates):.2f}")
        detail_column_2.metric("Gini", f"{gini(rates):.2f}")

        for member in members:
            member_id = member["id"]
            capacity = capacities.get(member_id, 0)
            assigned_hours = 0
            for task in tasks:
                if task.get("assignee") == member_id:
                    assigned_hours += task.get("est_hours", 0)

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
                f"**{member['name']}**：可用工時 {capacity:.1f} 小時；"
                f"分配工時 {assigned_hours:.1f} 小時；完成率 {progress_text}；{bias_text}"
            )
