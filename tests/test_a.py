# A 的驗收案例（負責：A）：案例 6、12、13、14、38、39、40、44、47、48、50、56–60（spec 第 17 節）
# 執行方式：在專案根目錄執行 python -m tests.test_a
# 案例 12、13 的畫面部分以手動操作檢查，這裡只測邏輯。
import sys
from pathlib import Path
from types import SimpleNamespace

import ui.state
from logic.export import build_backup, build_chat_context, format_summary, format_week, normalize_data, parse_backup
from logic.planner import assign_tasks, calc_share, reassign_unfinished
from logic.members import next_member_id, parse_member_names, remove_member
from logic.storage import load_json, save_json
from ui.state import redo_last, track_history, undo_last, update_tasks
from unittest.mock import patch

from ai.tasks import split_tasks_with_ai
from logic.fairness import summarize_fairness
from logic.task_ops import add_all_member_copies, copy_task_for_all, is_all_member_copy

# 測試用的暫存資料夾，測完會刪掉
TMP_DIR = Path(__file__).parent / "_tmp_test_a"

results = []


def check(name, ok):
    """印出單一檢查的結果，並記錄是否通過。
    輸入：name 案例名稱 str；ok 是否通過 bool
    輸出：無
    """
    results.append(ok)
    print(f"{'通過' if ok else '失敗'}：{name}")


def case_6():
    """案例 6：含中文的資料用 save_json 寫入，再用 load_json 讀回，內容一字不差。"""
    path = TMP_DIR / "tasks.json"
    data = {"tasks": [{"id": "T1", "title": "整理問題陳述與訪談", "est_hours": 3.5, "assignee": None}]}
    save_json(str(path), data)
    check("案例 6 中文檔案：讀回內容一字不差", load_json(str(path), {"tasks": []}) == data)

    # 檔案裡的中文要直接存成中文，不是 \u 跳脫字元
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    check("案例 6 中文檔案：檔案內直接存中文", "整理問題陳述與訪談" in text)


def storage_edge_cases():
    """load_json、save_json 的邊界情況（spec 14 最後一段）。"""
    default = {"tasks": []}

    # 檔案不存在：回傳預設值
    missing = TMP_DIR / "missing.json"
    check("讀取不存在的檔案回傳預設值", load_json(str(missing), default) == {"tasks": []})

    # 內容損壞：回傳預設值，不當機
    broken = TMP_DIR / "broken.json"
    broken.write_text("{這不是 JSON", encoding="utf-8")
    check("讀取損壞的檔案回傳預設值", load_json(str(broken), default) == {"tasks": []})

    # 損壞的檔案改名成 .bak 保留，內容不變
    backup = TMP_DIR / "broken.json.bak"
    backup_text = backup.read_text(encoding="utf-8") if backup.exists() else ""
    check("損壞的檔案備份成 .bak", backup_text == "{這不是 JSON" and not broken.exists())

    # 最外層不是 dict 也算損壞，同樣備份
    not_dict = TMP_DIR / "list.json"
    not_dict.write_text("[1, 2]", encoding="utf-8")
    result_not_dict = load_json(str(not_dict), default)
    check("最外層不是 dict 時回傳預設值並備份",
          result_not_dict == {"tasks": []} and (TMP_DIR / "list.json.bak").exists())

    # 回傳的預設值是複本：改它不會改到原本的 default
    result = load_json(str(missing), default)
    result["tasks"].append("x")
    check("回傳的預設值是複本", default == {"tasks": []})

    # 資料夾不存在時會自動建立
    nested = TMP_DIR / "new_folder" / "settings.json"
    save_json(str(nested), {"notice_accepted": True})
    check("資料夾不存在時自動建立", load_json(str(nested), {}) == {"notice_accepted": True})


def case_14():
    """案例 14：做過任務的 m2 改為不再參與並保留完成紀錄；沒做過任務的 m3 直接移除。"""
    members = [
        {"id": "m1", "name": "組員甲", "active": True},
        {"id": "m2", "name": "組員乙", "active": True},
        {"id": "m3", "name": "組員丙", "active": True},
    ]
    tasks = [
        {"id": "T1", "title": "整理需求", "est_hours": 3, "assignee": "m2", "locked": True, "status": "todo"},
        {"id": "T2", "title": "製作簡報", "est_hours": 2, "assignee": "m1", "locked": True, "status": "todo"},
        {"id": "T3", "title": "訪談", "est_hours": 4, "assignee": "m2", "locked": False, "status": "done"},
    ]
    members_after_m2, tasks_after_m2 = remove_member(members, tasks, "m2")
    new_members, new_tasks = remove_member(members_after_m2, tasks_after_m2, "m3")

    m2 = [member for member in new_members if member["id"] == "m2"]
    check("案例 14 刪除組員：m2 仍在名單但 active 為 false", len(m2) == 1 and m2[0]["active"] is False)
    check("案例 14 刪除組員：m3 從名單移除", [m["id"] for m in new_members] == ["m1", "m2"])
    t1, t2, t3 = new_tasks
    check("案例 14 刪除組員：T1 改成未指派並取消固定", t1["assignee"] is None and t1["locked"] is False)
    check("案例 14 刪除組員：T3 已完成，仍屬 m2", t3["assignee"] == "m2" and t3["status"] == "done")
    check("案例 14 刪除組員：別人的任務不變", t2["assignee"] == "m1" and t2["locked"] is True)
    check("案例 14 刪除組員：不改動傳入的原資料",
          len(members) == 3 and members[1]["active"] is True and tasks[0]["assignee"] == "m2")


def member_names_cases():
    """parse_member_names：逗號、頓號、換行分隔，去除空白、重複與已存在的姓名（spec 3.1）。"""
    result = parse_member_names("小明, 小華、小美\n小明\n\n 阿杰 ，小王", ["阿杰"])
    check("貼上全組姓名：拆開並去除空白、重複與已存在的姓名", result == ["小明", "小華", "小美", "小王"])
    check("貼上全組姓名：空字串回傳空 list", parse_member_names("  \n、", []) == [])


def case_38():
    """案例 38：備份後還原內容一字不差；不是備份檔時回傳錯誤訊息。"""
    project = {"name": "期末報告", "description": "做一個小工具", "start": "2026-11-30", "deadline": "2026-12-27"}
    members = [{"id": "m1", "name": "小明", "weekly_hours": 6.0, "unavailable_dates": ["2026-12-01"],
                "active": True, "skills": ["簡報製作"], "joined": None}]
    tasks = [{"id": "T1", "title": "寫報告", "est_hours": 3.0, "est_source": "ai", "category": "文書撰寫",
              "due_date": "2026-12-10", "group": None, "assignee": "m1", "locked": True, "status": "doing",
              "actual_hours": None, "depends_on": []}]
    data, error = parse_backup(build_backup(project, members, tasks))
    check("案例 38 備份還原：內容一字不差",
          error is None and data == {"project": project, "members": members, "tasks": tasks})
    check("案例 38 備份還原：不是 JSON 時回傳錯誤訊息",
          parse_backup("不是 JSON") == (None, "這不是 FairSplit 的備份檔"))
    check("案例 38 備份還原：別的 JSON 也不接受",
          parse_backup('{"tasks": []}') == (None, "這不是 FairSplit 的備份檔"))
    check("案例 38 備份還原：備份檔不含 settings 與金鑰",
          "settings" not in build_backup(project, members, tasks) and "API" not in build_backup(project, members, tasks))


def case_39():
    """案例 39：舊版或少欄位的資料，讀入時補齊並轉成新格式。"""
    project = {"name": "舊專題", "project_type": "程式專題", "start": "2026-11-23", "deadline": "2026-12-18"}
    members = [{"id": "m1", "name": "組員甲", "weekly_hours": 0}]
    tasks = [{"id": "T1", "title": "寫報告", "est_hours": 3, "preferred": "m1"}]
    new_project, new_members, new_tasks = normalize_data(project, members, tasks)

    check("案例 39 讀檔相容：project_type 被刪除", "project_type" not in new_project)
    member = new_members[0]
    check("案例 39 讀檔相容：組員欄位補齊，weekly_hours 0 改為 null",
          member["weekly_hours"] is None and member["active"] is True and member["skills"] == []
          and member["joined"] is None and member["unavailable_dates"] == [])
    task = new_tasks[0]
    check("案例 39 讀檔相容：任務沒有 preferred，其他欄位為預設值",
          "preferred" not in task and task["est_hours"] == 3 and task["est_source"] == "manual"
          and task["category"] is None and task["due_date"] is None and task["group"] is None
          and task["assignee"] is None and task["locked"] is False and task["status"] == "todo"
          and task["actual_hours"] is None and task["depends_on"] == [])
    check("案例 39 讀檔相容：不改動傳入的原資料", "project_type" in project and "preferred" in tasks[0])

    _, _, odd_tasks = normalize_data({}, [], [{"id": "T1", "title": "x", "est_hours": "三小時"}])
    check("讀檔相容：工時不是數字時改為 null", odd_tasks[0]["est_hours"] is None)
    odd_project, _, _ = normalize_data({"start": "壞掉", "deadline": None}, [], [])
    check("讀檔相容：日期壞掉時改用預設值，期間剛好 4 週",
          format_week(odd_project["start"], odd_project["deadline"], odd_project["start"]) == "第 1 週／共 4 週")


def case_40():
    """案例 40：純文字摘要的預設內容與各勾選項目。"""
    project = {"name": "期末報告", "start": "2026-11-30", "deadline": "2026-12-18"}
    members = [
        {"id": "m1", "name": "小明", "active": True, "weekly_hours": 6},
        {"id": "m2", "name": "小華", "active": True, "weekly_hours": 6},
        {"id": "m3", "name": "小美", "active": True, "weekly_hours": None},
        {"id": "m4", "name": "阿杰", "active": False, "weekly_hours": None},
    ]
    tasks = [
        {"id": "T1", "title": "寫報告", "est_hours": 3, "due_date": "2026-12-10", "assignee": "m1", "status": "done"},
        {"id": "T2", "title": "做簡報", "est_hours": 2, "due_date": None, "assignee": "m1", "status": "todo"},
        {"id": "T3", "title": "查資料", "est_hours": 4, "due_date": None, "assignee": "m2", "status": "todo"},
        {"id": "T4", "title": "測試", "est_hours": 1, "due_date": None, "assignee": None, "status": "todo"},
    ]
    capacities = {"m1": 24, "m2": 24, "m3": 24, "m4": 0}
    text = format_summary(project, members, tasks, capacities, set())
    check("案例 40 純文字摘要：不勾選時只列誰做什麼",
          text == "期末報告｜分工（截止 12/18）\n小明：寫報告、做簡報\n小華：查資料\n小美：（目前沒有任務）\n未指派：測試")

    text = format_summary(project, members, tasks, capacities, {"預計工時", "截止日", "目前進度"})
    check("案例 40 純文字摘要：勾選預計工時、截止日、目前進度",
          "小明：寫報告（3 小時，12/10 前，已完成）、做簡報（2 小時）" in text)
    text = format_summary(project, members, tasks, capacities, {"每人合計工時", "可用時數與負載率"})
    check("案例 40 純文字摘要：勾選每人合計工時、可用時數與負載率",
          "小明：寫報告、做簡報　共 5 小時　可用 24 小時，負載率 0.21" in text)
    check("案例 40 純文字摘要：沒填時數的人不寫負載率，標「時數未填」",
          "小美：（目前沒有任務）　共 0 小時　時數未填（以約 24 小時估算）" in text)

    order_tasks = [dict(tasks[1], due_date="2026-12-12"), tasks[0]]
    check("案例 40 純文字摘要：依截止日排序",
          "小明：寫報告、做簡報" in format_summary(project, members, order_tasks, capacities, set()))

    group_tasks = tasks + [
        {"id": "T5", "title": "上台排練（全員）", "est_hours": 1, "group": "T5", "assignee": "m1", "status": "done"},
        {"id": "T6", "title": "上台排練（全員）", "est_hours": 1, "group": "T5", "assignee": "m2", "status": "todo"},
    ]
    text = format_summary(project, members, group_tasks, capacities, {"每人合計工時"})
    check("案例 40 純文字摘要：全員參與另列一行，仍計入合計",
          text.endswith("全員：上台排練") and "小明：寫報告、做簡報　共 6 小時" in text)


def case_44_48():
    """案例 44、48：返回上一步，以及連續返回多步。"""
    base = {"project": {"name": "期末報告"}, "members": [{"id": "m1", "name": "小明"}],
            "tasks": [{"id": "T1"}], "tasks_version": 0, "history": []}
    ui.state.st = SimpleNamespace(session_state=dict(base))
    state = ui.state.st.session_state
    track_history()
    update_tasks([{"id": "T1", "assignee": "m1"}], undo_label="分配")
    track_history()
    labels = [step["label"] for step in state["history"]]
    undo_last()
    check("案例 44 返回上一步：記下「分配」，返回後 tasks 回到寫入前、歷史清空，版本每次加 1",
          labels == ["分配"] and state["tasks"] == [{"id": "T1"}] and state["history"] == []
          and state["tasks_version"] == 2)

    ui.state.st = SimpleNamespace(session_state={**base, "availability_hours_m1": 6, "tasks_selected_task": "T1"})
    state = ui.state.st.session_state
    track_history()
    update_tasks(["A"], undo_label="分配")
    track_history()
    update_tasks(["B"])
    track_history()
    state["members"] = [{"id": "m1", "name": "小華"}]
    track_history()
    labels = [step["label"] for step in state["history"]]
    undo_last()
    first = state["members"][0]["name"] == "小明" and state["tasks"] == ["B"]
    widget_cleared = "availability_hours_m1" not in state and state.get("tasks_selected_task") == "T1"
    undo_last()
    second = state["tasks"] == ["A"]
    undo_last()
    third = state["tasks"] == [{"id": "T1"}] and state["history"] == []
    undo_last()
    check("案例 48 連續返回：三步的名稱、依序返回到最初，再按不做事",
          labels == ["分配", "修改任務", "修改組員與可用時間"] and first and second and third
          and state["tasks"] == [{"id": "T1"}])
    check("案例 48 返回後清掉從資料帶初值的輸入元件，其他暫存 key 保留", widget_cleared)


def case_50():
    """案例 50：取消返回，以及有新的修改後不能再取消返回。"""
    base = {"project": {"name": "期末報告"}, "members": [], "tasks": ["最初"], "tasks_version": 0,
            "history": [], "redo": []}
    ui.state.st = SimpleNamespace(session_state=dict(base))
    state = ui.state.st.session_state
    track_history()
    update_tasks(["A"], undo_label="分配")
    track_history()
    update_tasks(["B"], undo_label="拆分任務")
    track_history()
    undo_last()
    undo_last()
    back = state["tasks"] == ["最初"] and len(state["redo"]) == 2
    redo_last()
    again = (state["tasks"] == ["A"] and [step["label"] for step in state["history"]] == ["分配"]
             and [step["label"] for step in state["redo"]] == ["拆分任務"])
    update_tasks(["C"])
    track_history()
    cleared = state["redo"] == []
    redo_last()
    check("案例 50 取消返回：返回兩次再取消一次回到 A；有新的修改後清空，再按不做事",
          back and again and cleared and state["tasks"] == ["C"])


def case_47():
    """案例 47：AI 對話的專題背景包含專題、組員、任務 id 與狀態。"""
    project = {"name": "期末報告", "description": "", "start": "2026-11-30", "deadline": "2026-12-28"}
    members = [
        {"id": "m1", "name": "小明", "weekly_hours": 6, "active": True, "skills": ["簡報製作"], "joined": None},
        {"id": "m2", "name": "小華", "weekly_hours": None, "active": True, "skills": [], "joined": None},
    ]
    tasks = [
        {"id": "T1", "title": "寫報告", "est_hours": 4, "assignee": "m1", "locked": True, "status": "doing"},
        {"id": "T2", "title": "查資料", "est_hours": None, "assignee": None, "locked": False, "status": "todo"},
    ]
    text = build_chat_context(project, members, tasks, {"m1": 24, "m2": 24}, "2026-12-07")
    expected = ["期末報告", "第 2 週", "小明", "6", "簡報製作", "小華", "以 6 小時估算",
                "T1", "寫報告", "固定", "進行中", "T2", "查資料", "待估", "尚未指派"]
    missing = [word for word in expected if word not in text]
    check("案例 47 對話的專題背景：包含全部需要的內容" + (f"（缺少 {missing}）" if missing else ""), not missing)


def week_cases():
    """format_week：週次算法（spec 4.7）。"""
    check("週次：第一天是第 1 週", format_week("2026-11-30", "2026-12-27", "2026-11-30") == "第 1 週／共 4 週")
    check("週次：第 8 天是第 2 週", format_week("2026-11-30", "2026-12-27", "2026-12-07") == "第 2 週／共 4 週")
    check("週次：29 天的期間共 5 週", format_week("2026-11-30", "2026-12-28", "2026-11-30") == "第 1 週／共 5 週")
    check("週次：尚未開始與已過截止日",
          format_week("2026-11-30", "2026-12-27", "2026-11-29") == "尚未開始（共 4 週）"
          and format_week("2026-11-30", "2026-12-27", "2026-12-28") == "已過截止日")


def member_id_cases():
    """next_member_id：取現有 id 數字部分的最大值加 1。"""
    check("沒有組員時 id 為 m1", next_member_id([]) == "m1")
    check("刪過組員後 id 不重複", next_member_id([{"id": "m1"}, {"id": "m3"}]) == "m4")
    check("數字比大小而不是比字串", next_member_id([{"id": "m9"}, {"id": "m10"}]) == "m11")


def case_56_to_58():
    """案例 56–58：平均分配量、多類型擅長的兩輪分配、重排優先給擅長者。"""
    check(
        "案例 56 平均分配量：可用工時不到平均的人以可用工時計",
        calc_share({"m1": 4, "m2": 20, "m3": 20}, 24) == 10
        and calc_share({"m1": 10, "m2": 10}, 7) == 3.5,
    )
    tasks = [
        {"id": "T1", "est_hours": 8},
        {"id": "T2", "est_hours": 6, "category": "程式開發"},
        {"id": "T3", "est_hours": 6, "category": "文書撰寫"},
        {"id": "T4", "est_hours": 2, "category": "程式開發"},
    ]
    check(
        "案例 57 擅長者在平均分配量加 2 小時內拿到第二個擅長任務",
        assign_tasks(
            tasks,
            {"m1": 20, "m2": 20, "m3": 20},
            {"m1": ["程式開發"], "m2": ["文書撰寫"]},
        )
        == {"T2": "m1", "T3": "m2", "T4": "m1", "T1": "m3"},
    )
    members = [
        {"id": member_id, "name": member_id, "weekly_hours": 7, "unavailable_dates": [],
         "active": True, "skills": skills, "joined": None}
        for member_id, skills in [("m1", []), ("m2", []), ("m3", ["程式開發"])]
    ]
    tasks = [
        {"id": "T1", "est_hours": 4, "assignee": "m1", "status": "todo"},
        {"id": "T2", "est_hours": 3, "assignee": None, "status": "todo", "category": "程式開發"},
    ]
    check(
        "案例 58 重排時總負擔差 2 小時內優先給擅長者",
        reassign_unfinished(tasks, members, "2026-11-23", "2026-11-30", "2026-12-13") == {"T2": "m3"},
    )


def case_59():
    """案例 59：全員參與的任務跟著組員異動（spec 4.6），以及白話總結的「可用時間較少」（spec 4.4）。"""
    base = [{"id": "T1", "title": "上台", "est_hours": 2, "assignee": None, "locked": False, "status": "todo",
             "actual_hours": None, "due_date": None, "group": None, "depends_on": [], "category": "上台報告"},
            {"id": "T2", "title": "寫報告", "est_hours": 4, "assignee": "m3", "locked": False, "status": "todo",
             "actual_hours": None, "due_date": None, "group": None, "depends_on": [], "category": None}]
    tasks = copy_task_for_all(base, "T1", ["m1", "m2", "m3"])
    members = [{"id": m, "name": m, "weekly_hours": 6, "unavailable_dates": [], "active": True,
                "skills": [], "joined": None} for m in ["m1", "m2", "m3"]]
    _, after_remove = remove_member(members, tasks, "m3")
    check("案例 59 刪除組員時刪掉他那份全員任務，其他任務改為未指派",
          [t["id"] for t in after_remove] == ["T1", "T2", "T3"]
          and next(t for t in after_remove if t["id"] == "T2")["assignee"] is None)
    added = add_all_member_copies(after_remove, "m4")
    new_copy = added[-1]
    check("案例 59 新組員補上一份全員任務（指派給他、固定、未開始）",
          len(added) == 4 and new_copy["id"] == "T4" and new_copy["assignee"] == "m4"
          and new_copy["locked"] and new_copy["group"] == "T1" and is_all_member_copy(new_copy)
          and add_all_member_copies(added, "m4") == added)
    done = [dict(t, status="done") if t.get("group") else t for t in after_remove]
    check("案例 59 全員任務都已完成時，新組員不補", add_all_member_copies(done, "m4") == done)
    project = {"name": "期末報告", "deadline": "2026-12-18"}
    only_all = [t for t in tasks if t.get("group")]
    text = format_summary(project, members, only_all, {"m1": 20, "m2": 20, "m3": 20}, {"每人合計工時"})
    check("案例 59 只有全員任務的人寫「（只有全員的任務）」，不寫「目前沒有任務」",
          "m1：（只有全員的任務）　共 2 小時" in text and "目前沒有任務" not in text)
    response = '{"tasks": [{"title": "上台", "est_hours": 2, "all_members": true}, {"title": "做海報", "est_hours": 3}]}'
    with patch("ai.tasks.call_ai", return_value=(response, None)):
        generated, _ = split_tasks_with_ai("專題", "2026-12-18", 3, 2, {},
                                           [{"title": t["title"], "est_hours": 2} for t in tasks], "", [], "add")
    check("案例 59 補充模式不會把已有的全員任務再加一次",
          [t["title"] for t in generated] == ["做海報"])
    names = {"m1": "甲", "m2": "乙", "m3": "丙"}
    check("案例 59 只是分得少、還有空的人不算「可用時間較少」",
          summarize_fairness({"m1": 20, "m2": 12, "m3": 11}, {"m1": 22.9, "m2": 18, "m3": 12}, [], names)
          == "分工有落差：其他人從 12 到 20 小時，可以考慮調整；可用時間較少：丙（分到 11／可用 12 小時）")


def case_60():
    """案例 60：任務太大、有人超過可用時間時，把負載率最高者的任務移走或互換（spec 4.3 第 6 步）。"""
    capacities = {"m1": 22.9, "m2": 18, "m3": 12, "m4": 23.1}
    skills = {"m1": ["資料蒐集", "文書撰寫"], "m2": ["統整協調", "上台報告"], "m3": ["美編設計"], "m4": ["文書撰寫"]}
    rows = [(12, "資料蒐集"), (10, "資料蒐集"), (10, "資料蒐集"), (14, "文書撰寫"), (12, "美編設計"), (6, "統整協調")]
    tasks = [{"id": f"T{i + 1}", "est_hours": h, "category": c} for i, (h, c) in enumerate(rows)]
    tasks += [{"id": f"T{7 + i}", "est_hours": 3, "locked": True, "assignee": m} for i, m in enumerate(capacities)]
    result = assign_tasks(tasks, capacities, skills)
    loads = {m: sum(t["est_hours"] for t in tasks if result[t["id"]] == m) for m in capacities}
    check("案例 60 (a) 有人超過可用時間時再調整：最高負載率從 1.17 降到 1.08，固定的任務不動",
          loads == {"m1": 21, "m2": 17, "m3": 13, "m4": 25}
          and all(result[f"T{7 + i}"] == m for i, m in enumerate(capacities)))
    capacities = {"m1": 22.9, "m2": 18, "m3": 12, "m4": 18}
    rows = [(6, "文書撰寫")] * 5 + [(8, "資料蒐集"), (6, "資料蒐集"), (4, "美編設計"), (3, "美編設計"), (3, "統整協調")]
    tasks = [{"id": f"T{i + 1}", "est_hours": h, "category": c} for i, (h, c) in enumerate(rows)]
    tasks += [{"id": f"T{11 + i}", "est_hours": 2, "locked": True, "assignee": m} for i, m in enumerate(capacities)]
    result = assign_tasks(tasks, capacities, skills)
    loads = {m: sum(t["est_hours"] for t in tasks if result[t["id"]] == m) for m in capacities}
    check("案例 60 (b) 沒有人超過但有落差（22／17／9／14）時拉近工時，不讓任何人超過",
          loads == {"m1": 17, "m2": 17, "m3": 12, "m4": 16})


def remove_tmp_dir():
    """刪掉測試用的暫存資料夾。"""
    if not TMP_DIR.exists():
        return
    # 由深到淺刪除：先刪檔案，再刪資料夾
    for item in sorted(TMP_DIR.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if item.is_dir():
            item.rmdir()
        else:
            item.unlink()
    TMP_DIR.rmdir()


def main():
    """依序執行 A 的驗收案例。
    輸入：無
    輸出：無；有任何失敗時以非 0 結束，讓 run_tests.py 判斷
    """
    print("== A 的驗收案例 ==")
    remove_tmp_dir()
    TMP_DIR.mkdir()
    try:
        case_6()
        storage_edge_cases()
        case_14()
        member_id_cases()
        member_names_cases()
        case_38()
        case_39()
        case_40()
        case_44_48()
        case_50()
        case_47()
        week_cases()
        case_56_to_58()
        case_59()
        case_60()
    finally:
        remove_tmp_dir()
    if not all(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
