# B 的驗收案例（負責：B）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
import sys

from logic.capacity import calc_capacity, count_available_days, effective_hours
from logic.planner import (
    assign_tasks,
    pick_member,
    reassign_unfinished,
    sort_tasks,
    topo_order,
)
from logic.task_ops import (
    copy_task_for_all,
    merge_ai_tasks,
    next_task_id,
    split_task,
)


results = []


def check(name, ok):
    """印出單一檢查結果並記錄是否通過。
    輸入：name 案例名稱 str；ok 是否通過 bool
    輸出：無
    """
    results.append(ok)
    print(f"{'通過' if ok else '失敗'}：{name}")


def case_7():
    """案例 7：依期間天數與不可用日期計算可用天數及可用工時。"""
    start = "2026-11-23"
    deadline = "2026-12-18"
    member = {
        "weekly_hours": 8,
        "unavailable_dates": ["2026-12-01"],
    }

    available_days = count_available_days(
        start,
        deadline,
        member["unavailable_dates"],
    )
    capacity = calc_capacity(member, start, deadline)
    check("案例 7 可用天數為 25 天", available_days == 25)
    expected_capacity = 8 / 7 * 25
    check("案例 7 可用工時約為 28.6 小時", abs(capacity - expected_capacity) <= 0.01)

    unavailable_with_duplicates_and_outside = [
        "2026-12-01",
        "2026-12-01",
        "2026-11-22",
        "2026-12-19",
    ]
    check(
        "重複及期間外的不可用日期不重複扣除",
        count_available_days(
            start,
            deadline,
            unavailable_with_duplicates_and_outside,
        ) == 25,
    )
    check(
        "起訖同一天時兩端都計入",
        count_available_days("2026-11-23", "2026-11-23", []) == 1,
    )


def case_24_effective_hours():
    """案例 24：留空的人取「分擔其他人做不完的工時」與「有填者的平均」較大的值。"""
    start, deadline = "2026-11-30", "2026-12-20"
    members_a = [
        {"id": "m1", "weekly_hours": 8, "active": True},
        {"id": "m2", "weekly_hours": 4, "active": True},
        {"id": "m3", "weekly_hours": None, "active": True},
    ]
    members_c = [
        {"id": "m1", "weekly_hours": 6, "active": True},
        {"id": "m2", "weekly_hours": None, "active": True},
        {"id": "m3", "weekly_hours": 4, "active": False},
    ]
    members_blank = [
        {"id": "m1", "weekly_hours": None, "active": True},
        {"id": "m2", "weekly_hours": None, "active": True},
    ]
    check(
        "案例 24 (a) 其他人時間不夠：(60 − 36) ÷ 21 × 7 = 8 > 平均 6",
        effective_hours(members_a, [{"est_hours": 30}, {"est_hours": 30}, {"est_hours": None}], start, deadline)
        == {"m1": 8, "m2": 4, "m3": 8},
    )
    check(
        "案例 24 (b) 其他人時間已經夠：取有填者的平均 6",
        effective_hours(members_a, [{"est_hours": 30}], start, deadline) == {"m1": 8, "m2": 4, "m3": 6},
    )
    check(
        "案例 24 (c) inactive 組員為 0 且不計入：(39 − 18) ÷ 21 × 7 = 7",
        effective_hours(members_c, [{"est_hours": 39}], start, deadline) == {"m1": 6, "m2": 7, "m3": 0},
    )
    check(
        "案例 24 (d) 都沒填：用全組人均需要時數 42 ÷ 2 ÷ 21 × 7 = 7",
        effective_hours(members_blank, [{"est_hours": 42}], start, deadline) == {"m1": 7, "m2": 7},
    )
    check(
        "案例 24 (e) 都沒填、只有待估任務：預設每週 6 小時",
        effective_hours(members_blank, [{"est_hours": None}], start, deadline) == {"m1": 6, "m2": 6},
    )


def case_25_joined_capacity():
    """案例 25：可用工時起點取起始日與加入日較晚者。"""
    period_start = "2026-11-30"
    deadline = "2026-12-13"
    joined_late = {
        "weekly_hours": 7,
        "unavailable_dates": [],
        "joined": "2026-12-07",
    }
    joined_early = {
        "weekly_hours": 7,
        "unavailable_dates": [],
        "joined": "2026-11-01",
    }
    joined_null = {"weekly_hours": 7, "unavailable_dates": [], "joined": None}
    check("案例 25 加入日晚於起始日時只計加入日起的 7 天", calc_capacity(joined_late, period_start, deadline) == 7)
    check("案例 25 加入日早於起始日時仍計 14 天", calc_capacity(joined_early, period_start, deadline) == 14)
    check("案例 25 joined 為 null 時計完整 14 天", calc_capacity(joined_null, period_start, deadline) == 14)
    check(
        "joined 晚於 deadline 時容量為 0，weekly_hours 為 null 不當掉",
        calc_capacity(
            {"weekly_hours": None, "joined": "2026-12-14"},
            period_start,
            deadline,
        ) == 0,
    )


def case_1_to_4():
    """案例 1 至 4：檢查工時平均、零可用與超載時的分配。"""
    equal_capacities = {"m1": 10, "m2": 10}
    equal_tasks = [
        {"id": "T1", "est_hours": 5},
        {"id": "T2", "est_hours": 3},
        {"id": "T3", "est_hours": 2},
    ]
    check(
        "案例 1 均等分配",
        assign_tasks(equal_tasks, equal_capacities)
        == {"T1": "m1", "T2": "m2", "T3": "m2"},
    )

    same_hours_tasks = [
        {"id": "T10", "est_hours": 3},
        {"id": "T2", "est_hours": 3},
        {"id": "T1", "est_hours": 4},
    ]
    sorted_tasks = sort_tasks(same_hours_tasks)
    sorted_ids = [task["id"] for task in sorted_tasks]
    check("相同工時依任務 id 數字部分排序", sorted_ids == ["T1", "T2", "T10"])
    check(
        "排序會回傳新 list 並保留原順序",
        sorted_tasks is not same_hours_tasks and same_hours_tasks[0]["id"] == "T10",
    )
    check(
        "放得下的組員接下後工時相同時優先可用工時較大者",
        pick_member(
            {"id": "T1", "est_hours": 2},
            {"m1": 0, "m2": 0},
            {"m1": 5, "m2": 10},
            {},
        ) == "m2",
    )

    unequal_tasks = [
        {"id": "T1", "est_hours": 6},
        {"id": "T2", "est_hours": 3},
        {"id": "T3", "est_hours": 1},
    ]
    check(
        "案例 2 在可用時間限制內平均總工時",
        assign_tasks(unequal_tasks, {"m1": 10, "m2": 5})
        == {"T1": "m1", "T2": "m2", "T3": "m2"},
    )

    zero_capacity_tasks = [
        {"id": "T1", "est_hours": 4},
        {"id": "T2", "est_hours": 2},
    ]
    check(
        "案例 3 排除零可用工時組員",
        assign_tasks(zero_capacity_tasks, {"m1": 10, "m2": 0})
        == {"T1": "m1", "T2": "m1"},
    )

    overload_tasks = [
        {"id": "T1", "est_hours": 8},
        {"id": "T2", "est_hours": 4},
    ]
    check(
        "案例 4 沒有人放得下時依負載率完成分配",
        assign_tasks(overload_tasks, {"m1": 5, "m2": 5})
        == {"T1": "m1", "T2": "m2"},
    )
    check(
        "沒有正數可用工時時回傳空 dict",
        assign_tasks(overload_tasks, {"m1": 0, "m2": 0}) == {},
    )


def case_9_and_18():
    """案例 9、18：固定與已完成任務保留原指派並計入分配工時。"""
    capacities = {"m1": 10, "m2": 10}
    locked_tasks = [
        {"id": "T1", "est_hours": 5, "assignee": "m2", "locked": True},
        {"id": "T2", "est_hours": 4},
        {"id": "T3", "est_hours": 2},
    ]
    expected = {"T1": "m2", "T2": "m1", "T3": "m1"}
    check(
        "案例 9 固定任務保留並計入總工時",
        assign_tasks(locked_tasks, capacities) == expected,
    )

    completed_tasks = [
        {"id": "T1", "est_hours": 5, "assignee": "m2", "status": "done"},
        {"id": "T2", "est_hours": 4},
        {"id": "T3", "est_hours": 2},
    ]
    check(
        "案例 18 已完成任務不重分並計入總工時",
        assign_tasks(completed_tasks, capacities) == expected,
    )


def case_20_and_21():
    """案例 20、21：擅長任務優先分配並檢查容許差距。"""
    skill_within_tolerance = [
        {"id": "T1", "est_hours": 4, "category": "簡報製作"},
        {"id": "T2", "est_hours": 3},
    ]
    check(
        "案例 20 採用容差內的擅長組員",
        assign_tasks(
            skill_within_tolerance,
            {"m1": 10, "m2": 10},
            {"m1": [], "m2": ["簡報製作"]},
        )
        == {"T1": "m2", "T2": "m1"},
    )

    skill_over_tolerance = [
        {"id": "T1", "est_hours": 8, "category": "程式開發"},
    ]
    check(
        "案例 21 不採用超過容差的擅長組員",
        assign_tasks(
            skill_over_tolerance,
            {"m1": 10, "m2": 5},
            {"m1": [], "m2": ["程式開發"]},
        )
        == {"T1": "m1"},
    )


def case_26_to_28():
    """案例 26–28：擅長者選擇、只分配未指派任務與待估任務。"""
    skill_tasks = [
        {
            "id": "T1",
            "est_hours": 2,
            "category": "簡報製作",
            "assignee": "m2",
            "locked": True,
        },
        {"id": "T2", "est_hours": 3, "category": "簡報製作"},
    ]
    check(
        "案例 26 擅長者中選接下後總工時最少的 m3",
        assign_tasks(
            skill_tasks,
            {"m1": 10, "m2": 10, "m3": 10},
            {"m1": [], "m2": ["簡報製作"], "m3": ["簡報製作"]},
        ) == {"T1": "m2", "T2": "m3"},
    )

    assigned_tasks = [
        {"id": "T1", "est_hours": 5, "assignee": "m2"},
        {"id": "T2", "est_hours": 4, "assignee": None},
    ]
    check(
        "案例 27 only_unassigned 固定已有負責人的任務",
        assign_tasks(
            assigned_tasks,
            {"m1": 10, "m2": 10},
            only_unassigned=True,
        ) == {"T1": "m2", "T2": "m1"},
    )
    check(
        "案例 27 一般分配可重新分配未固定任務",
        assign_tasks(assigned_tasks, {"m1": 10, "m2": 10})
        == {"T1": "m1", "T2": "m2"},
    )

    estimated_tasks = [
        {"id": "T1", "est_hours": None},
        {"id": "T2", "est_hours": 3},
    ]
    check(
        "案例 28 待估任務不分配，已估任務正常分配",
        assign_tasks(estimated_tasks, {"m1": 10}) == {"T2": "m1"},
    )
    check(
        "案例 28 待估工時排序有防護且負載為 3/10",
        [task["id"] for task in sort_tasks(estimated_tasks)] == ["T2", "T1"]
        and (estimated_tasks[1]["est_hours"] / 10) == 0.3,
    )


def case_15_ai_task_merge():
    """案例 15：保留固定任務，替換其他任務並補上 AI 任務欄位。"""
    existing_tasks = [
        {
            "id": "T1",
            "title": "保留的任務",
            "est_hours": 2,
            "est_source": "manual",
            "assignee": "m1",
            "locked": True,
            "status": "todo",
            "actual_hours": None,
            "category": None,
            "due_date": None,
            "group": None,
            "depends_on": [],
        },
        {
            "id": "T2",
            "title": "要被取代的任務",
            "est_hours": 4,
            "est_source": "manual",
            "assignee": None,
            "locked": False,
            "status": "todo",
            "actual_hours": None,
            "category": None,
            "due_date": None,
            "group": None,
            "depends_on": [],
        },
    ]
    ai_tasks = [
        {"title": "AI 任務甲", "est_hours": 3},
        {"title": "AI 任務乙", "est_hours": 1.5},
    ]

    merged_tasks = merge_ai_tasks(existing_tasks, ai_tasks)
    expected_tasks = [
        existing_tasks[0],
        {
            "id": "T3",
            "title": "AI 任務甲",
            "est_hours": 3,
            "est_source": "ai",
            "assignee": None,
            "locked": False,
            "status": "todo",
            "actual_hours": None,
            "due_date": None,
            "group": None,
            "depends_on": [],
            "category": None,
        },
        {
            "id": "T4",
            "title": "AI 任務乙",
            "est_hours": 1.5,
            "est_source": "ai",
            "assignee": None,
            "locked": False,
            "status": "todo",
            "actual_hours": None,
            "due_date": None,
            "group": None,
            "depends_on": [],
            "category": None,
        },
    ]
    check("案例 15 保留固定任務、移除未固定任務並新增 T3、T4", merged_tasks == expected_tasks)
    check("案例 15 不修改原任務資料", existing_tasks[1]["title"] == "要被取代的任務")

    completed_and_replaced = [
        {"id": "T2", "title": "已完成", "est_hours": 1, "status": "done"},
        {"id": "T10", "title": "待替換", "est_hours": 2, "status": "todo"},
    ]
    merged_with_completed = merge_ai_tasks(
        completed_and_replaced,
        [{"title": "新 AI 任務", "est_hours": 2}],
    )
    check(
        "保留已完成任務，且新 ID 依完整舊清單的最大編號接續",
        [task["id"] for task in merged_with_completed] == ["T2", "T11"]
        and merged_with_completed[0]["status"] == "done",
    )
    add_mode = merge_ai_tasks(
        existing_tasks,
        [{"title": "補充任務", "est_hours": 1, "category": "資料蒐集"}],
        mode="add",
    )
    check(
        "案例 31 add 模式保留全部舊任務並附上 AI 任務類型",
        [task["id"] for task in add_mode] == ["T1", "T2", "T3"]
        and add_mode[2]["category"] == "資料蒐集"
        and "preferred" not in add_mode[2],
    )

    check("案例 15 新任務 id 從 T3 接續", next_task_id(existing_tasks) == "T3")
    check("空任務清單的第一個 id 為 T1", next_task_id([]) == "T1")

    tasks_with_gaps = [
        {"id": "T2"},
        {"id": "T10"},
        {"id": "T4"},
    ]
    check("任務 id 依最大數字編號接續", next_task_id(tasks_with_gaps) == "T11")


def case_19_and_29_split_task():
    """案例 19、29：依份數拆分工時、名稱與協作群組。"""
    tasks = [
        {
            "id": "T1",
            "title": "寫報告",
            "est_hours": 5,
            "est_source": "manual",
            "assignee": "m1",
            "locked": True,
            "status": "doing",
            "actual_hours": 1.5,
            "category": "文書撰寫",
            "due_date": "2026-12-10",
            "group": None,
            "depends_on": [],
        },
        {
            "id": "T2",
            "title": "校對",
            "est_hours": 2,
            "est_source": "manual",
            "assignee": None,
            "locked": False,
            "status": "todo",
            "actual_hours": None,
            "category": "資料蒐集",
            "due_date": None,
            "group": None,
            "depends_on": [],
        },
    ]

    split_tasks = split_task(tasks, "T1")
    first_task = split_tasks[0]
    second_task = split_tasks[2]
    check(
        "案例 19 原任務名稱、工時及負責人狀態正確",
        first_task["title"] == "寫報告（1/2）"
        and first_task["est_hours"] == 2.5
        and first_task["assignee"] == "m1"
        and first_task["locked"] is True
        and first_task["group"] == "T1",
    )
    check(
        "案例 19 新任務名稱、id、工時及協作欄位正確",
        second_task["id"] == "T3"
        and second_task["title"] == "寫報告（2/2）"
        and second_task["est_hours"] == 2.5
        and second_task["assignee"] is None
        and second_task["locked"] is False
        and second_task["status"] == "todo"
        and second_task["actual_hours"] is None
        and second_task["group"] == "T1"
        and second_task["category"] == "文書撰寫"
        and second_task["due_date"] == "2026-12-10",
    )
    check("拆分不修改傳入的任務", tasks[0]["title"] == "寫報告" and tasks[0]["est_hours"] == 5)

    short_task = {
        "id": "T4",
        "title": "檢查",
        "est_hours": 0.5,
        "assignee": None,
        "locked": False,
    }
    short_tasks = [short_task]
    result = split_task(short_tasks, "T4")
    check("案例 19 工時 0.5 的任務不拆分", result == short_tasks and len(result) == 1)

    rounding_result = split_task(
        [{"id": "T1", "title": "準備簡報", "est_hours": 3.5}],
        "T1",
    )
    check(
        "拆分工時無法整除時向上進位到 0.5 小時",
        rounding_result[0]["est_hours"] == 2
        and rounding_result[1]["est_hours"] == 1.5,
    )

    long_title_result = split_task(
        [{"id": "T1", "title": "甲" * 29, "est_hours": 2}],
        "T1",
    )
    check(
        "29 字名稱拆分後兩個名稱都不超過 30 字",
        len(long_title_result[0]["title"]) <= 30
        and len(long_title_result[1]["title"]) <= 30,
    )

    three_parts = split_task(
        [{"id": "T1", "title": "訪談", "est_hours": 6, "assignee": "m1"}],
        "T1",
        3,
    )
    check(
        "案例 29 拆三份工時、名稱與 group 正確",
        [(task["id"], task["title"], task["est_hours"], task["group"])
         for task in three_parts]
        == [
            ("T1", "訪談（1/3）", 2, "T1"),
            ("T2", "訪談（2/3）", 2, "T1"),
            ("T3", "訪談（3/3）", 2, "T1"),
        ]
        and three_parts[0]["assignee"] == "m1"
        and three_parts[1]["assignee"] is None
        and three_parts[2]["locked"] is False,
    )
    five_hours = split_task(
        [{"id": "T1", "title": "報告", "est_hours": 5}],
        "T1",
        3,
    )
    check(
        "案例 29 拆三份時後兩份無條件捨去至 0.5 小時",
        [task["est_hours"] for task in five_hours] == [2, 1.5, 1.5],
    )


def case_30_copy_task_for_all():
    """案例 30：為全員建立固定且同工時的協作任務。"""
    tasks = [
        {
            "id": "T1",
            "title": "上台排練",
            "est_hours": 1,
            "est_source": "manual",
            "category": "上台報告",
            "due_date": "2026-12-18",
            "group": None,
            "assignee": None,
            "locked": False,
            "status": "todo",
            "actual_hours": None,
            "depends_on": [],
        }
    ]
    copied = copy_task_for_all(tasks, "T1", ["m1", "m2"])
    check(
        "案例 30 原任務與新增任務都指派、固定並屬同一 group",
        [
            (
                task["id"],
                task["title"],
                task["est_hours"],
                task["assignee"],
                task["locked"],
                task["group"],
            )
            for task in copied
        ]
        == [
            ("T1", "上台排練（全員）", 1, "m1", True, "T1"),
            ("T2", "上台排練（全員）", 1, "m2", True, "T1"),
        ]
        and copied[1]["category"] == "上台報告"
        and copied[1]["due_date"] == "2026-12-18"
        and copied[1]["status"] == "todo"
        and copied[1]["actual_hours"] is None,
    )
    check(
        "全員參與不修改傳入的任務",
        tasks[0]["title"] == "上台排練" and tasks[0]["assignee"] is None,
    )


def case_22_topo_order():
    """第二版：排序依賴任務並回報無效或循環相依。"""
    tasks = [
        {"id": "T3", "depends_on": ["T1"]},
        {"id": "T2", "depends_on": []},
        {"id": "T1", "depends_on": []},
    ]
    ordered_tasks, error = topo_order(tasks)
    check(
        "拓撲排序先完成相依任務，並穩定保留可執行任務順序",
        [task["id"] for task in ordered_tasks] == ["T2", "T1", "T3"]
        and error is None,
    )

    cyclic_tasks = [
        {"id": "T1", "depends_on": ["T2"]},
        {"id": "T2", "depends_on": ["T1"]},
        {"id": "T3", "depends_on": ["T2"]},
    ]
    ordered_tasks, error = topo_order(cyclic_tasks)
    check(
        "拓撲排序回報循環中的任務",
        ordered_tasks == []
        and error is not None
        and "T1" in error
        and "T2" in error
        and "T3" not in error,
    )

    ordered_tasks, error = topo_order(
        [{"id": "T1", "depends_on": ["T9"]}],
    )
    check(
        "拓撲排序回報不存在的相依任務",
        ordered_tasks == [] and error is not None and "T9" in error,
    )


def case_32_to_34_reassign_unfinished():
    """案例 32–34：依總負擔與剩餘容量執行最少變動重排。"""
    members = [
        {"id": "m1", "weekly_hours": 7, "unavailable_dates": [], "joined": None},
        {"id": "m2", "weekly_hours": 7, "unavailable_dates": [], "joined": None},
        {"id": "m3", "weekly_hours": 7, "unavailable_dates": [], "joined": None},
    ]
    tasks = [
        {
            "id": "T1",
            "est_hours": 4,
            "actual_hours": 6,
            "status": "done",
            "assignee": "m1",
        },
        {"id": "T2", "est_hours": 10, "status": "todo", "assignee": "m1"},
        {"id": "T3", "est_hours": 6, "status": "todo", "assignee": "m1"},
        {"id": "T4", "est_hours": 8, "status": "doing", "assignee": "m2"},
        {"id": "T5", "est_hours": 4, "status": "todo", "assignee": "m3"},
        {"id": "T6", "est_hours": 2, "status": "todo", "assignee": "m2"},
    ]
    check(
        "案例 32 移動符合超出量的最小任務至容量足夠者",
        reassign_unfinished(
            tasks,
            members,
            "2026-11-23",
            "2026-11-30",
            "2026-12-13",
        ) == {"T3": "m3"},
    )

    impossible_tasks = [
        {"id": "T1", "est_hours": 20, "status": "todo", "assignee": "m1"},
        {"id": "T2", "est_hours": 14, "status": "todo", "assignee": "m2"},
    ]
    check(
        "案例 33 沒有接手容量時不產生重排建議",
        reassign_unfinished(
            impossible_tasks,
            members[:2],
            "2026-11-23",
            "2026-11-30",
            "2026-12-13",
        ) == {},
    )

    unassigned_tasks = [
        {"id": "T1", "est_hours": 4, "status": "todo", "assignee": "m1"},
        {"id": "T2", "est_hours": 3, "status": "todo", "assignee": None},
    ]
    check(
        "案例 34 將未指派任務交給接下後總負擔最少者",
        reassign_unfinished(
            unassigned_tasks,
            members[:2],
            "2026-11-23",
            "2026-11-30",
            "2026-12-13",
        ) == {"T2": "m2"},
    )

    uneven_capacity_members = [
        {"id": "m1", "weekly_hours": 20, "unavailable_dates": [], "joined": None},
        {"id": "m2", "weekly_hours": 5, "unavailable_dates": [], "joined": None},
    ]
    uneven_capacity_tasks = [
        {"id": "T1", "est_hours": 10, "status": "todo", "assignee": "m1"},
        {"id": "T2", "est_hours": 3, "status": "todo", "assignee": "m2"},
        {"id": "T3", "est_hours": 3, "status": "todo", "assignee": None},
    ]
    check(
        "重排以接下後總負擔選人，不按負載率排序",
        reassign_unfinished(
            uneven_capacity_tasks,
            uneven_capacity_members,
            "2026-11-23",
            "2026-11-30",
            "2026-12-13",
        ) == {"T3": "m2"},
    )


def case_51_reassign_skip_unfit_task():
    """案例 51：優先挑的任務沒人接得下時，改試下一個可移動的任務。"""
    members = [
        {"id": "m1", "weekly_hours": 7, "unavailable_dates": [], "joined": None},
        {"id": "m2", "weekly_hours": 7, "unavailable_dates": [], "joined": None},
    ]
    tasks = [
        {"id": "T1", "est_hours": 10, "status": "doing", "assignee": "m1"},
        {"id": "T2", "est_hours": 6, "status": "todo", "assignee": "m1"},
        {"id": "T3", "est_hours": 3, "status": "todo", "assignee": "m1"},
        {"id": "T4", "est_hours": 11, "status": "doing", "assignee": "m2"},
    ]
    check(
        "案例 51 優先挑的任務沒人接得下時，改移下一個接得下的任務",
        reassign_unfinished(
            tasks,
            members,
            "2026-11-23",
            "2026-11-30",
            "2026-12-13",
        ) == {"T3": "m2"},
    )


def main():
    """執行 B 的驗收案例。
    輸入：無
    輸出：無；有任何失敗時以非 0 結束
    """
    print("== B 的驗收案例 ==")
    case_7()
    case_24_effective_hours()
    case_25_joined_capacity()
    case_1_to_4()
    case_9_and_18()
    case_20_and_21()
    case_26_to_28()
    case_15_ai_task_merge()
    case_19_and_29_split_task()
    case_30_copy_task_for_all()
    case_22_topo_order()
    case_32_to_34_reassign_unfinished()
    case_51_reassign_skip_unfit_task()
    if not all(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
