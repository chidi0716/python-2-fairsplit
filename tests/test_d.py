# D 的驗收案例（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與所在檔案須完全一致。
import os
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pandas as pd

from ai.availability import (
    build_availability_prompt,
    parse_availability_with_ai,
)
from ai.chat import chat_about_assignment, chat_about_tasks
from ai.client import call_ai, parse_ai_json
from ai.files import extract_text
from ai.tasks import (
    build_task_prompt,
    normalize_task,
    split_tasks_with_ai,
)
from logic.validators import validate_availability
from ui.tasks import render_tasks_tab

results = []


def check(name, passed):
    """記錄並印出一項案例的結果。
    輸入：name 案例名稱 str；passed 是否通過 bool
    輸出：無
    """
    results.append(bool(passed))
    print(f"{'通過' if passed else '失敗'}：{name}")


def case_5():
    response = (None, "error")
    with patch("ai.tasks.call_ai", return_value=response):
        tasks, messages = split_tasks_with_ai(
            "公平分工工具",
            "2026-12-18",
            4,
            3,
            {},
            [],
            "",
            [],
            "replace",
        )
    check(
        "案例 5 AI 沒有回應時提供手動新增訊息",
        tasks == []
        and messages
        == ["AI 沒有回應，請手動新增任務或稍後再試"],
    )


def case_8():
    response = (
        '```json\n{"tasks": ['
        '{"title": "整理需求", "est_hours": 2, "category": "資料蒐集"},'
        '{"title": "錯誤任務", "est_hours": -2},'
        '{"title": "製作原型", "est_hours": 1.5}]}'
        "\n```"
    )
    with patch("ai.tasks.call_ai", return_value=(response, None)):
        tasks, messages = split_tasks_with_ai(
            "公平分工工具",
            "2026-12-18",
            4,
            3,
            {},
            [],
            "",
            [],
            "replace",
        )
    check(
        "案例 8 保留兩個合法任務",
        tasks
        == [
            {
                "title": "整理需求",
                "est_hours": 2.0,
                "category": "資料蒐集",
            },
            {"title": "製作原型", "est_hours": 1.5, "category": None},
        ],
    )
    check(
        "案例 8 提示有一個任務看不懂",
        messages == ["AI 回應有 1 個任務看不懂，已略過"],
    )


def case_10():
    response = (
        '```json\n{"weekly_hours": 6, "unavailable_dates": '
        '["2026-12-01", "2027-01-05"]}\n```'
    )
    with patch(
        "ai.availability.call_ai",
        return_value=(response, None),
    ) as call_ai_mock:
        data, messages = parse_availability_with_ai(
            "每週 6 小時，12/1 不能工作",
            "2026-11-23",
            "2026-12-18",
        )
    prompt = call_ai_mock.call_args.args[0]
    check(
        "案例 10 保留期間內日期並略過期間外日期",
        data == {"weekly_hours": 6.0, "unavailable_dates": ["2026-12-01"]}
        and any("不合法" in message or "日期" in message for message in messages),
    )
    check(
        "可用時間提示詞有共同語言及固定忙碌日規則",
        prompt.startswith("請用繁體中文回答。")
        and "每週固定不能工作的日子" in prompt
        and "2026-11-23 到 2026-12-18" in prompt,
    )


def case_11():
    responses = [
        ("not JSON", None),
        (
            '{"weekly_hours": null, "unavailable_dates": ["2026-12-01"]}',
            None,
        ),
    ]
    with patch("ai.availability.call_ai", side_effect=responses):
        invalid, invalid_messages = parse_availability_with_ai(
            "最近比較忙",
            "2026-11-23",
            "2026-12-18",
        )
        partial, partial_messages = parse_availability_with_ai(
            "最近比較忙",
            "2026-11-23",
            "2026-12-18",
        )
    check(
        "案例 11 看不懂時回傳 None 並提示手動填寫",
        invalid is None
        and "請手動填寫每週可用小時" in " ".join(invalid_messages),
    )
    check(
        "案例 11 小時為 null 時保留合法請假日期",
        partial
        == {"weekly_hours": None, "unavailable_dates": ["2026-12-01"]}
        and "請手動填寫每週可用小時" in " ".join(partial_messages),
    )


def case_41():
    normalized, _ = normalize_task(
        {"title": " 寫報告 ", "est_hours": "3"}
    )
    alias, _ = normalize_task({"title": "寫報告", "hours": 2.25})
    truncated, _ = normalize_task({"title": "名" * 31, "est_hours": 3})
    invalid, _ = normalize_task({"title": "任務", "est_hours": 0})
    capped, _ = normalize_task(
        {"title": "任務", "estimated_hours": "25 小時"}
    )
    response = (
        '收到。{"tasks": [{"title": "整理資料", "est_hours": "3"},'
        '{"title": "寫報告", "hours": 2.25}]}'
    )
    with patch("ai.tasks.call_ai", return_value=(response, None)):
        object_tasks, _ = split_tasks_with_ai(
            "專題",
            "2026-12-18",
            3,
            2,
            {},
            [],
            "",
            [],
            "replace",
        )
    list_response = '[{"title": "做簡報", "est_hours": 1}]'
    with patch("ai.tasks.call_ai", return_value=(list_response, None)):
        list_tasks, _ = split_tasks_with_ai(
            "專題",
            "2026-12-18",
            3,
            2,
            {},
            [],
            "",
            [],
            "replace",
        )
    check(
        "案例 41 寬鬆清理任務欄位與邊界",
        normalized["title"] == "寫報告"
        and normalized["est_hours"] == 3.0
        and alias["est_hours"] == 2.5
        and len(truncated["title"]) == 30
        and invalid is None
        and capped["est_hours"] == 20.0,
    )
    check(
        "案例 41 可解析前後有說明文字及頂層 list",
        [task["title"] for task in object_tasks] == ["整理資料", "寫報告"]
        and list_tasks[0]["title"] == "做簡報",
    )
    add_prompt = build_task_prompt(
        "專題",
        "2026-12-18",
        3,
        2,
        {},
        ["整理資料"],
        "",
        "add",
    )
    check(
        "補充模式的提示詞只要求補充一次且不要求重拆",
        add_prompt.count("請只補上還缺少的任務") == 1
        and "請把專題拆成 5 到 15 個任務" not in add_prompt,
    )
    check(
        "parse_ai_json 從說明文字擷取 JSON",
        parse_ai_json('答案如下：{"ok": true}') == {"ok": True},
    )


def case_42():
    normalized, _ = validate_availability(
        {
            "weekly_hours": "6小時",
            "unavailable_dates": ["12/08", "2026-12-08"],
        },
        "2026-11-30",
        "2026-12-28",
    )
    capped, messages = validate_availability(
        {"weekly_hours": 100, "unavailable_dates": []},
        "2026-11-30",
        "2026-12-28",
    )
    cross_year, cross_messages = validate_availability(
        {"weekly_hours": 6, "unavailable_dates": ["1/5"]},
        "2026-12-20",
        "2027-01-10",
    )
    check(
        "案例 42 小時字串解析與請假日期去重",
        normalized
        == {"weekly_hours": 6.0, "unavailable_dates": ["2026-12-08"]},
    )
    check(
        "案例 42 每週時數超過上限後截為 60",
        capped["weekly_hours"] == 60.0
        and "每週超過 60 小時，已改為 60" in messages,
    )
    check(
        "案例 42 跨年 M/D 日期補成截止年",
        cross_year
        == {"weekly_hours": 6.0, "unavailable_dates": ["2027-01-05"]}
        and not cross_messages,
    )


def case_43():
    utf8 = extract_text("a.txt", "第一週交題目".encode("utf-8"))
    cp950 = extract_text("b.txt", "繁體中文".encode("cp950"))
    image = extract_text("b.png", b"image bytes")
    unreadable = extract_text("bad.pdf", b"not a pdf")
    check(
        "案例 43 UTF-8、CP950 與圖片檔讀取",
        utf8 == ("第一週交題目", None)
        and cp950 == ("繁體中文", None)
        and image == ("", None),
    )
    check(
        "案例 43 無法讀取時回傳檔名訊息",
        unreadable == ("", "bad.pdf 讀不到文字"),
    )


def case_45():
    tasks = [
        {"id": "T1", "status": "todo", "assignee": "m1"},
        {"id": "T2", "status": "done", "assignee": "m1"},
        {"id": "T3", "status": "doing", "assignee": "m2"},
    ]
    members = [
        {"id": "m1", "name": "小明", "active": True},
        {"id": "m2", "name": "小華", "active": True},
        {"id": "m3", "name": "小美", "active": False},
    ]
    response = (
        '{"reply": "建議調整", "changes": ['
        '{"task": "T1", "to": "小華"},'
        '{"task": "T2", "to": "小華"},'
        '{"task": "T3", "to": "小美"},'
        '{"task": "T9", "to": "小明"},'
        '{"task": "T3", "to": "小華"}]}'
    )
    with patch("ai.chat.call_ai", return_value=(response, None)):
        result = chat_about_assignment([], "背景", "請建議", tasks, members)
    with patch("ai.chat.call_ai", return_value=("not JSON", None)):
        fallback = chat_about_assignment([], "背景", "請建議", tasks, members)
    check(
        "案例 45 換人建議依任務 id 並略過不合法項目",
        result == ("建議調整", {"T1": "m2"}),
    )
    check(
        "案例 45 AI 回應看不懂時回傳指定預設值",
        fallback == ("AI 暫時無法回答", {}),
    )


def case_46():
    history = []
    for round_number in range(1, 13):
        history.append({"role": "user", "content": f"第 {round_number} 題"})
        history.append({"role": "assistant", "content": f"回答 {round_number}"})
    original_fixed = {
        "id": "T1",
        "title": "固定任務",
        "est_hours": 1.0,
        "est_source": "manual",
        "category": None,
        "due_date": None,
        "group": None,
        "assignee": None,
        "locked": True,
        "status": "todo",
        "actual_hours": None,
        "depends_on": [],
    }
    original_assigned = {
        "id": "T2",
        "title": "整理資料",
        "est_hours": 2.0,
        "est_source": "manual",
        "category": None,
        "due_date": None,
        "group": None,
        "assignee": "m1",
        "locked": False,
        "status": "todo",
        "actual_hours": None,
        "depends_on": [],
    }
    response = (
        '{"reply": "已調整任務", "tasks": ['
        '{"id": "T2", "title": "查資料", "est_hours": 5},'
        '{"id": null, "title": "做海報", "est_hours": 2}]}'
    )
    with patch("ai.chat.call_ai", return_value=(response, None)) as call_ai_mock:
        reply, new_tasks = chat_about_tasks(
            history,
            "期末報告專題背景",
            [original_fixed, original_assigned],
            "請修改任務",
        )
    prompt = call_ai_mock.call_args.args[0]
    task_2 = next(task for task in new_tasks if task["id"] == "T2")
    poster = next(task for task in new_tasks if task["title"] == "做海報")
    numbered_rounds = [
        number
        for number in range(1, 13)
        if f"第 {number} 題" in prompt
    ]
    check(
        "案例 46 提示詞只帶最近十輪並包含本次訊息",
        numbered_rounds == list(range(3, 13))
        and "第 1 題" not in prompt
        and "第 2 題" not in prompt
        and "期末報告專題背景" in prompt
        and "請修改任務" in prompt,
    )
    check(
        "案例 46 固定任務原樣放回、既有任務保留負責人、新任務得 T3",
        new_tasks[0] == original_fixed
        and task_2["assignee"] == "m1"
        and task_2["est_hours"] == 5.0
        and poster["id"] == "T3",
    )
    check(
        "案例 46 對話提示詞不重複附上任務 JSON",
        "目前任務資料：" not in prompt
        and "目前組員資料：" not in prompt,
    )


def case_49():
    class RateLimitError(Exception):
        status_code = 429

    class ApiTimeoutError(Exception):
        pass

    class GenericApiError(Exception):
        pass

    environment = {
        "AI_BASE_URL": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "AI_MODEL": "gemini-3.1-flash-lite",
        "AI_API_KEY": "test-key",
    }
    exception_cases = [
        (RateLimitError("private message"), "quota"),
        (ApiTimeoutError("private message"), "timeout"),
        (GenericApiError("private message"), "error"),
    ]
    actual = []
    warning_calls = []
    for exception, expected in exception_cases:
        with patch.dict(os.environ, environment, clear=True):
            with patch("ai.client.load_dotenv"):
                with patch("ai.client.OpenAI", side_effect=exception):
                    with patch("ai.client.logger.warning") as logger_warning:
                        actual.append(call_ai("測試", timeout=15))
                        warning_calls.append(logger_warning.call_args)
    with patch.dict(os.environ, {}, clear=True):
        with patch("ai.client.load_dotenv"):
            with patch("ai.client.OpenAI") as openai_class:
                no_key_result = call_ai("測試")

    check(
        "案例 49 依 429、逾時與一般錯誤回傳錯誤種類",
        actual == [(None, kind) for _, kind in exception_cases],
    )
    check(
        "案例 49 日誌不含完整錯誤內容或 API 金鑰",
        all(
            call.args == ("AI 呼叫失敗：%s", expected)
            for call, (_, expected) in zip(warning_calls, exception_cases)
        ),
    )
    check(
        "案例 49 缺少金鑰時不呼叫服務",
        no_key_result == (None, "no_key") and not openai_class.called,
    )
    with patch("ai.tasks.call_ai", return_value=(None, "quota")):
        _, quota_messages = split_tasks_with_ai(
            "專題",
            "2026-12-18",
            3,
            2,
            {},
            [],
            "",
            [],
            "replace",
        )
    check(
        "案例 49 拆任務轉換額度錯誤訊息",
        quota_messages
        == ["AI 免費額度暫時用完，請過一分鐘再試，或改用手動輸入"],
    )
    with patch("ai.chat.call_ai", return_value=(None, "quota")):
        task_chat_error = chat_about_tasks([], "背景", [], "修改任務")
        assignment_chat_error = chat_about_assignment(
            [],
            "背景",
            "調整分工",
            [],
            [],
        )
    check(
        "案例 49 對話把錯誤種類轉成回覆訊息",
        task_chat_error
        == (
            "AI 免費額度暫時用完，請過一分鐘再試，或改用手動修改任務",
            None,
        )
        and assignment_chat_error
        == (
            "AI 免費額度暫時用完，請過一分鐘再試，或改用手動調整分工",
            {},
        ),
    )

    fake_client = MagicMock()
    fake_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(message=SimpleNamespace(content='{"tasks": []}'))
        ]
    )
    image = ("image/png", b"\x89PNG")
    with patch.dict(os.environ, environment, clear=True):
        with patch("ai.client.load_dotenv"):
            with patch(
                "ai.client.OpenAI",
                return_value=fake_client,
            ) as openai_mock:
                result = call_ai("圖片內容", images=[image], timeout=30)
    request = fake_client.chat.completions.create.call_args
    sent_content = request.kwargs["messages"][0]["content"]
    client_options = openai_mock.call_args.kwargs
    check(
        "圖片使用 base64 image_url 同一則訊息且採用指定逾時",
        result == ('{"tasks": []}', None)
        and client_options["timeout"] == 30
        and sent_content[0] == {"type": "text", "text": "圖片內容"}
        and sent_content[1]["type"] == "image_url"
        and "base64," in sent_content[1]["image_url"]["url"],
    )


def _render_editor_case(tasks, edited_rows, click_action=None, members=None):
    session_state = {
        "project": {
            "description": "一個足夠長的公平分工專題描述",
            "start": "2026-11-30",
            "deadline": "2026-12-18",
        },
        "members": members or [],
        "tasks": tasks,
        "capacities": {},
        "settings": {"ai_enabled": False},
        "tasks_version": 0,
    }
    streamlit_mock = MagicMock()
    streamlit_mock.session_state = session_state
    streamlit_mock.text_area.return_value = session_state["project"]["description"]
    streamlit_mock.file_uploader.return_value = []
    streamlit_mock.button.return_value = False
    streamlit_mock.chat_input.return_value = None
    streamlit_mock.data_editor.return_value = pd.DataFrame(edited_rows)
    columns = [MagicMock() for _ in range(4)]
    for column in columns:
        column.button.return_value = False
    columns[1].number_input.return_value = 2
    if click_action == "split":
        columns[2].button.return_value = True
    elif click_action == "copy":
        columns[3].button.return_value = True
    if tasks:
        columns[0].selectbox.return_value = tasks[0]["id"]
    streamlit_mock.columns.return_value = columns

    def update_for_test(new_tasks, undo_label=None):
        session_state["tasks"] = list(new_tasks)

    with patch("ui.tasks.st", streamlit_mock):
        with patch("ui.tasks.update_tasks", side_effect=update_for_test) as update:
            render_tasks_tab()
    return session_state, streamlit_mock, update


def case_task_editor_partial_rows():
    original = {
        "id": "T1",
        "title": "舊任務",
        "est_hours": 2.0,
        "est_source": "manual",
        "category": None,
        "due_date": None,
        "group": None,
        "assignee": None,
        "locked": False,
        "status": "todo",
        "actual_hours": None,
        "depends_on": [],
    }
    blank_row = {
        "id": None,
        "title": "",
        "est_hours": None,
        "ai": "",
        "category": "",
        "due_date": None,
        "locked": False,
    }
    edited = {
        "id": "T1",
        "title": "修改後任務",
        "est_hours": 4.0,
        "ai": "",
        "category": "",
        "due_date": None,
        "locked": False,
    }
    state, streamlit_mock, update = _render_editor_case(
        [original],
        [blank_row, edited],
    )
    check(
        "分頁 1 名稱空白的列不擋其他列寫入",
        update.called
        and state["tasks"][0]["title"] == "修改後任務"
        and state["tasks"][0]["est_hours"] == 4.0
        and streamlit_mock.rerun.called
        and any(
            "名稱空白" in call.args[0]
            for call in streamlit_mock.warning.call_args_list
        ),
    )

    edited_without_hours = dict(edited)
    edited_without_hours["est_hours"] = None
    state, _, update = _render_editor_case(
        [original],
        [edited_without_hours],
    )
    check(
        "分頁 1 工時留空可以寫入 null",
        update.called and state["tasks"][0]["est_hours"] is None,
    )

    ai_task = dict(original, est_source="ai")
    state, streamlit_mock, update = _render_editor_case(
        [ai_task],
        [edited],
    )
    ai_column_config = streamlit_mock.column_config.TextColumn.call_args.kwargs
    check(
        "手動修改工時會標為 manual，AI 欄唯讀",
        update.called
        and state["tasks"][0]["est_source"] == "manual"
        and ai_column_config.get("disabled") is True,
    )

    fixed_task = dict(
        original,
        title="固定任務",
        est_hours=5.0,
        assignee="m1",
        locked=True,
    )
    state, streamlit_mock, update = _render_editor_case(
        [fixed_task],
        [
            {
                "id": "T1",
                "title": "固定任務",
                "est_hours": 5.0,
                "ai": "",
                "category": "",
                "due_date": None,
                "locked": True,
            }
        ],
        click_action="split",
    )
    split_first, split_second = state["tasks"]
    check(
        "分頁 1 可拆固定任務且保留第一份固定狀態",
        update.called
        and split_first["id"] == "T1"
        and split_first["locked"] is True
        and split_first["assignee"] == "m1"
        and split_second["id"] == "T2"
        and split_second["locked"] is False
        and split_second["assignee"] is None
        and streamlit_mock.rerun.called,
    )

    state, streamlit_mock, update = _render_editor_case(
        [original],
        [
            {
                "id": "T1",
                "title": "舊任務",
                "est_hours": 2.0,
                "ai": "",
                "category": "",
                "due_date": None,
                "locked": False,
            }
        ],
        click_action="copy",
        members=[
            {"id": "m1", "active": True},
            {"id": "m2", "active": True},
        ],
    )
    check(
        "全員參與寫入後立即 rerun 顯示新增任務",
        update.called
        and len(state["tasks"]) == 2
        and all(task["locked"] for task in state["tasks"])
        and streamlit_mock.rerun.called,
    )

    empty_state, empty_mock, _ = _render_editor_case([], [])
    populated_state, populated_mock, _ = _render_editor_case(
        [original],
        [
            {
                "id": "T1",
                "title": "舊任務",
                "est_hours": 2.0,
                "ai": "",
                "category": "",
                "due_date": None,
                "locked": False,
            }
        ],
    )
    empty_info = " ".join(
        str(call.args[0]) for call in empty_mock.info.call_args_list
    )
    editor_call = next(
        index
        for index, call in enumerate(empty_mock.method_calls)
        if call[0] == "data_editor"
    )
    caption_call = next(
        index
        for index, call in enumerate(empty_mock.method_calls)
        if call[0] == "caption"
        and "最下面的空白列" in str(call.args[0])
    )
    populated_editor_data = populated_mock.data_editor.call_args.args[0]
    check(
        "空任務提示只在任務清單為空時顯示，且表格下方有操作說明",
        "還沒有任務" in empty_info
        and not populated_mock.info.called
        and editor_call < caption_call,
    )
    check(
        "截止日空白以日期空值傳給表格",
        pd.api.types.is_datetime64_any_dtype(
            populated_editor_data["due_date"]
        )
        and pd.isna(populated_editor_data["due_date"].iloc[0]),
    )


def main():
    """依序執行 D 的 v2.0 離線驗收案例。
    輸入：無
    輸出：有任何失敗時以非 0 結束
    """
    print("== D 的驗收案例 ==")
    case_5()
    case_8()
    case_10()
    case_11()
    case_41()
    case_42()
    case_43()
    case_45()
    case_46()
    case_49()
    case_task_editor_partial_rows()
    if not all(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
