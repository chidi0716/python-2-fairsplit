# C 的驗收案例（負責：C）：案例 1–4（指標部分）、17、22、23（spec 第 17 節）
# 執行方式：在專案根目錄執行 python -m tests.test_c
import sys

from logic.fairness import (
    calc_load_rates,
    calc_progress,
    calc_work_share,
    calc_time_share,
    calc_total_burden,
    find_overload,
    format_load_formula,
    estimate_bias,
    gini,
    max_min_ratio,
    summarize_fairness,
    std_dev,
)

results = []


def check(name, ok):
    # 做什麼：印出檢查結果並記錄狀態；輸入：案例名稱與結果 bool；輸出：無。
    results.append(ok)
    print(f"{'通過' if ok else '失敗'}：{name}")


def close_to(actual, expected):
    # 做什麼：比較數字是否在規格容差內；輸入：實際值與預期值；輸出：bool。
    return actual is not None and abs(actual - expected) <= 0.01


def case_1():
    # 做什麼：驗證均等負載率；輸入：案例 1 手算的分配；輸出：無。
    tasks = [
        {"assignee": "m1", "est_hours": 5},
        {"assignee": "m2", "est_hours": 3},
        {"assignee": "m2", "est_hours": 2},
    ]
    rates = calc_load_rates(tasks, {"m1": 10, "m2": 10})
    check("案例 1 負載率為 0.5／0.5", rates == {"m1": 0.5, "m2": 0.5})
    check("案例 1 最大最小比為 1.0", close_to(max_min_ratio(rates), 1.0))
    check("案例 1 標準差與 Gini 為 0", std_dev(rates) == 0 and gini(rates) == 0)


def case_2():
    # 做什麼：驗證不均等負載率指標；輸入：案例 2 手算的分配；輸出：無。
    tasks = [
        {"assignee": "m1", "est_hours": 6},
        {"assignee": "m2", "est_hours": 3},
        {"assignee": "m1", "est_hours": 1},
    ]
    rates = calc_load_rates(tasks, {"m1": 10, "m2": 5})
    check("案例 2 負載率為 0.7／0.6", rates == {"m1": 0.7, "m2": 0.6})
    check("案例 2 最大最小比約為 1.17", close_to(max_min_ratio(rates), 1.17))
    check("案例 2 標準差約為 0.05", close_to(std_dev(rates), 0.05))
    check("案例 2 Gini 約為 0.04", close_to(gini(rates), 0.04))


def case_3():
    # 做什麼：驗證零可用工時不參與負載率計算；輸入：案例 3 手算的分配；輸出：無。
    tasks = [
        {"assignee": "m1", "est_hours": 4},
        {"assignee": "m1", "est_hours": 2},
    ]
    rates = calc_load_rates(tasks, {"m1": 10, "m2": 0})
    check("案例 3 零可用工時的 m2 不列入負載率", rates == {"m1": 0.6})
    check("案例 3 最大最小比為 1.0", close_to(max_min_ratio(rates), 1.0))
    check("沒有負載率時最大最小比無法計算", max_min_ratio({}) is None)


def case_4():
    # 做什麼：驗證超載判斷；輸入：案例 4 手算的分配；輸出：無。
    tasks = [
        {"assignee": "m1", "est_hours": 8},
        {"assignee": "m2", "est_hours": 4},
    ]
    rates = calc_load_rates(tasks, {"m1": 5, "m2": 5})
    check("案例 4 負載率為 1.6／0.8", rates == {"m1": 1.6, "m2": 0.8})
    check("案例 4 只有 m1 超載", find_overload(rates) == ["m1"])


def case_17():
    # 做什麼：驗證每人與全組完成率；輸入：案例 17 的任務；輸出：無。
    tasks = [
        {"assignee": "m1", "est_hours": 5, "status": "done"},
        {"assignee": "m1", "est_hours": 3, "status": "todo"},
        {"assignee": "m2", "est_hours": 2, "status": "doing"},
    ]
    member_progress, team_progress = calc_progress(tasks)
    check("案例 17 m1 完成率為 0.625", close_to(member_progress["m1"], 0.625))
    check("案例 17 m2 完成率為 0", member_progress["m2"] == 0)
    check("案例 17 全組完成率為 0.5", close_to(team_progress, 0.5))
    check("沒有已指派任務時完成率無法計算", calc_progress([]) == ({}, None))
    tasks_with_unestimated = tasks + [
        {"assignee": "m1", "est_hours": None, "status": "done"},
    ]
    rates = calc_load_rates(tasks_with_unestimated, {"m1": 8, "m2": 2})
    progress, team_progress = calc_progress(tasks_with_unestimated)
    check(
        "est_hours 為 null 的任務不計入負載率與完成率",
        rates == {"m1": 1.0, "m2": 1.0}
        and close_to(progress["m1"], 0.625)
        and close_to(progress["m2"], 0)
        and close_to(team_progress, 0.5),
    )


def case_22():
    # 做什麼：驗證負載率算式與零可用時間；輸入：案例 22 數值；輸出：無。
    expected = "負載率 = 已分配工時 ÷ 可用工時 = 12 ÷ 15 = 0.80"
    check("案例 22 算式格式正確", format_load_formula(12, 15) == expected)
    check("案例 22 零可用工時不顯示算式", format_load_formula(0, 0) == "無可用工時")


def case_23():
    # 做什麼：驗證完成任務的實際與估計工時偏差平均；輸入：案例 23 任務；輸出：無。
    tasks = [
        {"id": "T1", "assignee": "m1", "est_hours": 4, "actual_hours": 5, "status": "done"},
        {"id": "T2", "assignee": "m1", "est_hours": 2, "actual_hours": 3, "status": "done"},
        {"id": "T3", "assignee": "m2", "est_hours": 3, "actual_hours": 3, "status": "done"},
        {"id": "T4", "assignee": "m2", "est_hours": 2, "actual_hours": None, "status": "done"},
        {"id": "T5", "assignee": "m1", "est_hours": 2, "actual_hours": 4, "status": "doing"},
        {"id": "T6", "assignee": None, "est_hours": 1, "actual_hours": 2, "status": "done"},
    ]
    original_tasks = [dict(task) for task in tasks]
    bias = estimate_bias(tasks)
    check("案例 23 m1 平均比值為 1.375", close_to(bias.get("m1"), 1.375))
    check("案例 23 m2 平均比值為 1.0", close_to(bias.get("m2"), 1.0))
    check("案例 23 結果只有 m1、m2", set(bias) == {"m1", "m2"})
    check("案例 23 空任務回傳空 dict", estimate_bias([]) == {})
    check("案例 23 不修改原任務", tasks == original_tasks)


def case_35():
    # 做什麼：驗證已完成工時使用實際值計算總負擔；輸入：案例 32 任務；輸出：無。
    tasks = [
        {"id": "T1", "assignee": "m1", "est_hours": 4, "actual_hours": 6, "status": "done"},
        {"id": "T2", "assignee": "m1", "est_hours": 10, "status": "todo"},
        {"id": "T3", "assignee": "m1", "est_hours": 6, "status": "todo"},
        {"id": "T4", "assignee": "m2", "est_hours": 8, "status": "doing"},
        {"id": "T5", "assignee": "m3", "est_hours": 4, "status": "todo"},
        {"id": "T6", "assignee": "m2", "est_hours": 2, "status": "todo"},
    ]
    check("案例 35 總負擔為 m1 22、m2 10、m3 4",
          calc_total_burden(tasks) == {"m1": 22, "m2": 10, "m3": 4})


def case_36():
    # 做什麼：驗證工作量與時間佔比；輸入：案例 36 任務及容量；輸出：無。
    tasks = [
        {"id": "T1", "assignee": "m1", "est_hours": 6},
        {"id": "T2", "assignee": "m2", "est_hours": 4},
        {"id": "T3", "assignee": None, "est_hours": 2},
    ]
    work_share = calc_work_share(tasks)
    time_share = calc_time_share({"m1": 30, "m2": 10, "m3": 0})
    check("案例 36 工作量佔比為 m1 0.6、m2 0.4",
          set(work_share) == {"m1", "m2"}
          and close_to(work_share["m1"], 0.6)
          and close_to(work_share["m2"], 0.4))
    check("案例 36 時間佔比為 m1 0.75、m2 0.25，排除 m3",
          time_share.keys() == {"m1", "m2"}
          and close_to(time_share["m1"], 0.75)
          and close_to(time_share["m2"], 0.25))


def case_37():
    # 做什麼：驗證公平總結的四種文字；輸入：案例 37 指標；輸出：無。
    names = {"m1": "小明", "m2": "小華"}
    check(
        "案例 37a 負載率接近時顯示平均總結",
        summarize_fairness({"m1": 0.25, "m2": 0.22}, [], names)
        == "分工平均：每人負載率在 0.22–0.25 之間，沒有人超過可用時間",
    )
    check(
        "案例 37b 超載時顯示姓名",
        summarize_fairness({"m1": 1.2, "m2": 0.5}, ["m1"], names)
        == "小明的工作超過可用時間",
    )
    check(
        "案例 37c 落差時不排名或列姓名",
        summarize_fairness({"m1": 0.9, "m2": 0.3}, [], names)
        == "分工有落差：負載率從 0.30 到 0.90，可以考慮調整",
    )
    check(
        "案例 37d 沒有負載率時顯示尚未分配",
        summarize_fairness({}, [], names) == "還沒有分配結果",
    )


def main():
    # 做什麼：執行 C 負責的驗收案例；輸入：無；輸出：失敗時以非 0 結束。
    print("== C 的驗收案例 ==")
    case_1()
    case_2()
    case_3()
    case_4()
    case_17()
    case_22()
    case_23()
    case_35()
    case_36()
    case_37()
    if not all(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
