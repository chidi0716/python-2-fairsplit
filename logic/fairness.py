# 負載率與公平指標（負責：C）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
def calc_load_rates(tasks, capacities):
    # 做什麼：計算有可用工時組員的負載率；輸入：任務 list 與可用工時 dict；輸出：組員 id 對負載率 dict。
    rates = {}
    for member_id, capacity in capacities.items():
        if capacity <= 0:
            continue

        assigned_hours = 0
        for task in tasks:
            if task.get("assignee") == member_id:
                assigned_hours += task.get("est_hours", 0)

        rates[member_id] = assigned_hours / capacity
    return rates


def format_load_formula(w, c):
    # 做什麼：建立負載率算式；輸入：分配工時 w 與可用工時 c；輸出：格式化算式 str。
    if c == 0:
        return "無可用工時"

    hours_text = f"{w:.1f}".rstrip("0").rstrip(".")
    capacity_text = f"{c:.1f}".rstrip("0").rstrip(".")
    rate = w / c
    return (
        "負載率 = 已分配工時 ÷ 可用工時 = "
        f"{hours_text} ÷ {capacity_text} = {rate:.2f}"
    )


def max_min_ratio(rates):
    # 做什麼：計算最大負載率除以最小負載率；輸入：負載率 dict；輸出：float，最小值為 0 時回傳 None。
    if not rates:
        return None

    minimum_rate = min(rates.values())
    if minimum_rate == 0:
        return None
    return max(rates.values()) / minimum_rate


def std_dev(rates):
    # 做什麼：計算負載率的母體標準差；輸入：負載率 dict；輸出：float。
    if not rates:
        return 0.0

    values = list(rates.values())
    average = sum(values) / len(values)
    squared_differences = 0
    for value in values:
        squared_differences += (value - average) ** 2
    return (squared_differences / len(values)) ** 0.5


def gini(rates):
    # 做什麼：計算負載率的 Gini 係數；輸入：負載率 dict；輸出：float。
    if not rates:
        return 0.0

    values = list(rates.values())
    average = sum(values) / len(values)
    if average == 0:
        return 0.0

    difference_sum = 0
    for first_value in values:
        for second_value in values:
            difference_sum += abs(first_value - second_value)

    count = len(values)
    return difference_sum / (2 * count * count * average)


def find_overload(rates):
    # 做什麼：找出負載率大於 1 的組員；輸入：負載率 dict；輸出：組員 id list。
    overloaded_members = []
    for member_id, rate in rates.items():
        if rate > 1:
            overloaded_members.append(member_id)
    return overloaded_members


def calc_progress(tasks):
    # 做什麼：計算每位組員與全組完成率；輸入：任務 list；輸出：每人完成率 dict 與全組完成率。
    member_hours = {}
    member_done_hours = {}
    total_assigned_hours = 0
    total_done_hours = 0

    for task in tasks:
        member_id = task.get("assignee")
        if member_id is None:
            continue

        hours = task.get("est_hours", 0)
        member_hours[member_id] = member_hours.get(member_id, 0) + hours
        total_assigned_hours += hours

        if task.get("status") == "done":
            member_done_hours[member_id] = member_done_hours.get(member_id, 0) + hours
            total_done_hours += hours

    member_progress = {}
    for member_id, assigned_hours in member_hours.items():
        if assigned_hours == 0:
            member_progress[member_id] = None
        else:
            done_hours = member_done_hours.get(member_id, 0)
            member_progress[member_id] = done_hours / assigned_hours

    if total_assigned_hours == 0:
        team_progress = None
    else:
        team_progress = total_done_hours / total_assigned_hours

    return member_progress, team_progress


def estimate_bias(tasks):
    """統計每位組員實際 ÷ 估計工時的平均（第二版）。
    輸入：含 actual_hours 的任務 list[dict]
    輸出：dict（組員 id → 平均比值）
    """
    member_ratios = {}

    for task in tasks:
        estimated_hours = task.get("est_hours")
        if (
            task.get("status") != "done"
            or task.get("assignee") is None
            or task.get("actual_hours") is None
            or estimated_hours is None
            or estimated_hours <= 0
        ):
            continue

        member_id = task["assignee"]
        ratio = task["actual_hours"] / estimated_hours
        member_ratios.setdefault(member_id, []).append(ratio)

    average_ratios = {}
    for member_id, ratios in member_ratios.items():
        average_ratios[member_id] = sum(ratios) / len(ratios)

    return average_ratios


# ---------- v2.0 空殼（C 實作，spec 4.4、4.7、16.1） ----------

def calc_work_share(tasks):
    """（v2.0 空殼）每人分到的工時佔全組已分配工時的比例（spec 4.4）。
    輸入：tasks 任務 list[dict]
    輸出：dict（組員 id → 比例）
    """
    return {}


def calc_time_share(capacities):
    """（v2.0 空殼）每人可用工時佔全組可用工時的比例（spec 4.4）。
    輸入：capacities 可用工時 dict
    輸出：dict（組員 id → 比例）
    """
    return {}


def calc_total_burden(tasks):
    """（v2.0 空殼）每人整個專題的總負擔小時（spec 4.7）。
    輸入：tasks 任務 list[dict]
    輸出：dict（組員 id → 小時）
    """
    return {}


def summarize_fairness(rates, overload, names):
    """（v2.0 空殼）一句白話總結（spec 4.4）。
    輸入：rates 負載率 dict；overload 超載組員 id list；names 組員 id → 姓名 dict
    輸出：str
    """
    return "還沒有分配結果"
