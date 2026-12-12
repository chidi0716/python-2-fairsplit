# 排序與分配（負責：B）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
from heapq import heappop, heappush

from logic.capacity import calc_capacity

SKILL_TOLERANCE = 2


def sort_tasks(tasks):
    """依工時大到小、再依 id 數字部分由小到大排序（spec 4.3 第 3 步）。
    輸入：tasks 任務 list[dict]
    輸出：排序後的新 list[dict]
    """
    sorted_tasks = sorted(
        tasks,
        key=lambda task: (
            task.get("est_hours") is None,
            -(task.get("est_hours") or 0),
            int(task["id"][1:]),
        ),
    )
    return sorted_tasks


def pick_member(task, loads, capacities, skills, share=None):
    """選出接下這個任務的組員（spec 4.3 第 4、5 步）。
    輸入：task 任務 dict；loads 目前工時 dict；capacities 可用工時 dict；skills 擅長 dict；
    share 平均分配量 float（第一輪才傳）
    輸出：組員 id str；第一輪沒有合適的擅長者時回傳 None
    """
    eligible_members = []
    for member_id in capacities:
        if capacities[member_id] > 0:
            eligible_members.append(member_id)

    if not eligible_members:
        raise ValueError("沒有可用工時大於 0 的組員")

    task_hours = task["est_hours"]

    fitting_members = [
        member_id
        for member_id in eligible_members
        if loads.get(member_id, 0) + task_hours <= capacities[member_id]
    ]
    if share is not None:
        # 第一輪：只考慮擅長、放得下且接下後不超過 share + SKILL_TOLERANCE 的人；沒有就留到第二輪
        fitting_members = [
            member_id
            for member_id in fitting_members
            if task.get("category") in skills.get(member_id, [])
            and loads.get(member_id, 0) + task_hours <= share + SKILL_TOLERANCE
        ]
        if not fitting_members:
            return None
    if fitting_members:
        def fitting_key(member_id):
            return (
                loads.get(member_id, 0) + task_hours,
                -capacities[member_id],
                int(member_id[1:]),
            )

        return min(fitting_members, key=fitting_key)

    return min(
        eligible_members,
        key=lambda member_id: (
            (loads.get(member_id, 0) + task_hours) / capacities[member_id],
            -capacities[member_id],
            int(member_id[1:]),
        ),
    )


def calc_share(capacities, total):
    """把總工時平均分給每人，可用工時不到平均的人以可用工時計，回傳其他人各分到的工時（spec 4.3 第 3 步）。
    輸入：capacities 可用工時 dict（皆 > 0）；total 總工時 float
    輸出：float
    """
    share = 0
    for index, member_id in enumerate(sorted(capacities, key=capacities.get)):
        share = total / (len(capacities) - index)
        if capacities[member_id] >= share:
            break
        total -= capacities[member_id]
    return share


def assign_tasks(tasks, capacities, skills=None, only_unassigned=False):
    """依可用工時、固定狀態、工時與擅長分配任務（spec 4.3）。
    輸入：tasks 任務 list[dict]；capacities 可用工時 dict；skills 擅長 dict 或 None；
    only_unassigned 是否只分配未指派任務 bool
    輸出：dict（任務 id → 組員 id），含維持原指派的任務
    """
    eligible_capacities = {}
    for member_id in capacities:
        if capacities[member_id] > 0:
            eligible_capacities[member_id] = capacities[member_id]

    if not eligible_capacities:
        return {}

    loads = {}
    for member_id in eligible_capacities:
        loads[member_id] = 0

    assignments = {}
    pending_tasks = []
    task_skills = skills or {}

    for task in tasks:
        if task.get("est_hours") is None:
            continue

        is_fixed = (
            task.get("locked", False)
            or task.get("status") == "done"
            or (only_unassigned and task.get("assignee") is not None)
        )
        if is_fixed:
            assignee = task.get("assignee")
            if assignee is not None:
                assignments[task["id"]] = assignee
                if assignee in loads:
                    loads[assignee] += task["est_hours"]
        else:
            pending_tasks.append(task)

    total = sum(loads.values()) + sum(task["est_hours"] for task in pending_tasks)
    share = calc_share(eligible_capacities, total)
    later_tasks = []
    for task in sort_tasks(pending_tasks):
        assignee = pick_member(task, loads, eligible_capacities, task_skills, share)
        if assignee is None:
            later_tasks.append(task)
            continue
        assignments[task["id"]] = assignee
        loads[assignee] += task["est_hours"]

    for task in later_tasks:
        assignee = pick_member(task, loads, eligible_capacities, task_skills)
        assignments[task["id"]] = assignee
        loads[assignee] += task["est_hours"]

    rebalance(assignments, loads, eligible_capacities, pending_tasks)
    return assignments


def rebalance(assignments, loads, capacities, movable):
    """分完後再調整（spec 4.3 第 6 步）：有人超過可用時間時，降低最高的負載率；沒有人超過、
    但白話總結會判定「分工有落差」時，在不讓任何人超過的前提下拉近工時。
    做法是把這次分配的一個任務移給別人或和別人互換，有改善才採用，重複到不能再改善。
    輸入：assignments 任務 id → 組員 id dict；loads 目前工時 dict；capacities 可用工時 dict（皆 > 0）；
          movable 這次分配的任務 list[dict]（固定、已完成的不動）
    輸出：無；直接修改 assignments 與 loads
    """
    def by_rate(trial):
        return sorted((trial[member_id] / capacities[member_id] for member_id in trial), reverse=True)

    def by_hours(trial):
        if any(trial[member_id] > capacities[member_id] for member_id in trial):
            return None
        return sorted(trial.values(), reverse=True)

    # 判斷「有落差」的方式和白話總結相同（spec 4.4）：可用時間較少、已接近自己上限的人不算
    top = max(loads.values())
    balanced = [hours for member_id, hours in loads.items()
                if not (capacities[member_id] < top and hours >= capacities[member_id] - 2)] or list(loads.values())
    if max(by_rate(loads)) > 1:
        score = by_rate
    elif max(balanced) - min(balanced) > max(top * 0.2, 2):
        score = by_hours
    else:
        return
    while True:
        best = (score(loads), None)
        for task in movable:
            owner = assignments[task["id"]]
            for other in [member_id for member_id in loads if member_id != owner]:
                for swap in [None] + [item for item in movable if assignments[item["id"]] == other]:
                    moved = task["est_hours"] - (swap["est_hours"] if swap else 0)
                    trial = {**loads, owner: loads[owner] - moved, other: loads[other] + moved}
                    if score(trial) is not None and score(trial) < best[0]:
                        best = (score(trial), (task, owner, other, swap, trial))
        if best[1] is None:
            return
        task, owner, other, swap, trial = best[1]
        loads.update(trial)
        assignments[task["id"]] = other
        if swap:
            assignments[swap["id"]] = owner


def topo_order(tasks):
    """依 depends_on 排出任務順序（第二版）。
    輸入：含 depends_on 的任務 list[dict]
    輸出：(順序 list, 錯誤訊息 str 或 None)
    """
    task_by_id = {}
    task_order = {}
    dependencies = {}

    for index, task in enumerate(tasks):
        task_id = task["id"]
        if task_id in task_by_id:
            return [], f"任務 id 重複：{task_id}"
        task_by_id[task_id] = task
        task_order[task_id] = index

    for task in tasks:
        task_id = task["id"]
        task_dependencies = list(dict.fromkeys(task.get("depends_on", [])))
        unknown_dependencies = [
            dependency
            for dependency in task_dependencies
            if dependency not in task_by_id
        ]
        if unknown_dependencies:
            missing_ids = "、".join(unknown_dependencies)
            return [], f"{task_id} 的相依任務不存在：{missing_ids}"
        dependencies[task_id] = task_dependencies

    dependent_tasks = {task_id: [] for task_id in task_by_id}
    remaining_dependencies = {}
    for task_id, task_dependencies in dependencies.items():
        remaining_dependencies[task_id] = len(task_dependencies)
        for dependency in task_dependencies:
            dependent_tasks[dependency].append(task_id)

    ready_tasks = []
    for task_id, dependency_count in remaining_dependencies.items():
        if dependency_count == 0:
            heappush(ready_tasks, (task_order[task_id], task_id))

    ordered_tasks = []
    while ready_tasks:
        _, task_id = heappop(ready_tasks)
        ordered_tasks.append(task_by_id[task_id])

        for dependent_id in dependent_tasks[task_id]:
            remaining_dependencies[dependent_id] -= 1
            if remaining_dependencies[dependent_id] == 0:
                heappush(
                    ready_tasks,
                    (task_order[dependent_id], dependent_id),
                )

    if len(ordered_tasks) == len(tasks):
        return ordered_tasks, None

    remaining_task_ids = {
        task_id
        for task_id, dependency_count in remaining_dependencies.items()
        if dependency_count > 0
    }
    visit_state = {}
    path = []

    def find_cycle(task_id):
        visit_state[task_id] = 1
        path.append(task_id)

        for dependency in dependencies[task_id]:
            if dependency not in remaining_task_ids:
                continue
            dependency_state = visit_state.get(dependency, 0)
            if dependency_state == 1:
                cycle_start = path.index(dependency)
                return path[cycle_start:] + [dependency]
            if dependency_state == 0:
                cycle = find_cycle(dependency)
                if cycle is not None:
                    return cycle

        path.pop()
        visit_state[task_id] = 2
        return None

    for task_id in task_by_id:
        if task_id in remaining_task_ids and visit_state.get(task_id, 0) == 0:
            cycle = find_cycle(task_id)
            if cycle is not None:
                cycle_path = " → ".join(cycle)
                return [], f"循環依賴：{cycle_path}"

    return [], "偵測到循環依賴"


def pick_receiver(task, receivers, total_burden, total_capacities, members):
    """重排時選出接手的組員（spec 4.7 第 3 步）。
    輸入：task 任務 dict；receivers 接得下的組員 id list；total_burden 總負擔 dict；
    total_capacities 整個專題的可用工時 dict；members 組員 list[dict]
    輸出：組員 id str
    """
    def burden_key(member_id):
        return (
            total_burden[member_id] + task["est_hours"],
            -total_capacities[member_id],
            int(member_id[1:]),
        )

    best_member = min(receivers, key=burden_key)
    skills = {member["id"]: member.get("skills", []) for member in members}
    skilled_members = [
        member_id for member_id in receivers if task.get("category") in skills[member_id]
    ]
    if skilled_members:
        skilled_member = min(skilled_members, key=burden_key)
        if total_burden[skilled_member] <= total_burden[best_member] + SKILL_TOLERANCE:
            return skilled_member
    return best_member


def reassign_unfinished(tasks, members, start, today, deadline):
    """依最少變動原則重排未開始任務並分配未指派任務（spec 4.7）。
    輸入：tasks 任務 list[dict]；members 已補有效時數的組員 list[dict]；
    start、today、deadline 日期 str
    輸出：dict（任務 id → 新組員 id），只含需換人或新指派的任務
    """
    member_ids = [member["id"] for member in members]
    total_capacities = {
        member["id"]: calc_capacity(member, start, deadline)
        for member in members
    }
    remaining_capacities = {
        member["id"]: calc_capacity(member, today, deadline)
        for member in members
    }
    remaining_work = {member_id: 0 for member_id in member_ids}
    total_burden = {member_id: 0 for member_id in member_ids}
    original_assignees = {}
    current_assignees = {}

    for task in tasks:
        task_id = task["id"]
        assignee = task.get("assignee")
        original_assignees[task_id] = assignee
        current_assignees[task_id] = assignee
        if assignee not in total_burden:
            continue

        if task.get("status") == "done":
            hours = task.get("actual_hours")
            if hours is None:
                hours = task.get("est_hours")
            if hours is not None:
                total_burden[assignee] += hours
        else:
            hours = task.get("est_hours")
            if hours is not None:
                total_burden[assignee] += hours
                remaining_work[assignee] += hours

    for member_id in member_ids:
        while remaining_work[member_id] > remaining_capacities[member_id]:
            excess = remaining_work[member_id] - remaining_capacities[member_id]
            movable_tasks = [
                task
                for task in tasks
                if current_assignees[task["id"]] == member_id
                and task.get("status") == "todo"
                and not task.get("locked", False)
                and task.get("est_hours") is not None
            ]
            if not movable_tasks:
                break

            # 依優先順序逐一試：先試工時 ≥ 超出量的任務（由小到大），再試其他任務（由大到小）；
            # 第一個有人接得下的就移過去，全部都沒人接得下才停止處理這位組員（spec 4.7 第 2、3 步）
            fitting_tasks = sorted(
                (task for task in movable_tasks if task["est_hours"] >= excess),
                key=lambda task: task["est_hours"],
            )
            other_tasks = sorted(
                (task for task in movable_tasks if task["est_hours"] < excess),
                key=lambda task: task["est_hours"],
                reverse=True,
            )
            task_to_move = None
            possible_receivers = []
            for candidate_task in fitting_tasks + other_tasks:
                task_hours = candidate_task["est_hours"]
                possible_receivers = [
                    candidate_id
                    for candidate_id in member_ids
                    if candidate_id != member_id
                    and remaining_capacities[candidate_id] > 0
                    and remaining_work[candidate_id] + task_hours
                    <= remaining_capacities[candidate_id]
                ]
                if possible_receivers:
                    task_to_move = candidate_task
                    break
            if task_to_move is None:
                break

            receiver = pick_receiver(
                task_to_move, possible_receivers, total_burden, total_capacities, members
            )

            current_assignees[task_to_move["id"]] = receiver
            remaining_work[member_id] -= task_hours
            remaining_work[receiver] += task_hours
            total_burden[member_id] -= task_hours
            total_burden[receiver] += task_hours

    unassigned_tasks = [
        task
        for task in tasks
        if task.get("assignee") is None
        and task.get("status") == "todo"
        and task.get("est_hours") is not None
    ]
    for task in sort_tasks(unassigned_tasks):
        task_hours = task["est_hours"]
        possible_receivers = [
            member_id
            for member_id in member_ids
            if remaining_capacities[member_id] > 0
            and remaining_work[member_id] + task_hours
            <= remaining_capacities[member_id]
        ]
        if not possible_receivers:
            continue

        receiver = pick_receiver(
            task, possible_receivers, total_burden, total_capacities, members
        )

        current_assignees[task["id"]] = receiver
        remaining_work[receiver] += task_hours
        total_burden[receiver] += task_hours

    return {
        task_id: assignee
        for task_id, assignee in current_assignees.items()
        if assignee is not None and assignee != original_assignees[task_id]
    }
