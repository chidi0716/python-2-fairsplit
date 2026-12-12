# 分頁 1「任務」（負責：D）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。

from datetime import date, datetime
import math
from pathlib import Path

import pandas as pd
import streamlit as st

from ai.chat import chat_about_tasks
from ai.files import extract_text
from ai.tasks import estimate_hours_with_ai, split_tasks_with_ai
from logic.export import build_chat_context
from logic.task_ops import (
    CATEGORIES,
    copy_task_for_all,
    merge_ai_tasks,
    next_task_id,
    split_task,
)
from ui.state import render_undo_buttons, update_tasks


_DEFAULT_TASK_FIELDS = {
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


def _apply_pending_tasks():
    pending_tasks = st.session_state.get("tasks_pending_tasks")
    if pending_tasks is None:
        return
    update_tasks(pending_tasks, undo_label="AI 修改任務")
    history = list(st.session_state.get("tasks_chat_history", []))
    history.append(
        {"role": "user", "content": "（組長已套用這次的修改）"}
    )
    st.session_state["tasks_chat_history"] = history
    st.session_state["tasks_pending_tasks"] = None
    st.toast("已套用 AI 修改")


def _discard_pending_tasks():
    if st.session_state.get("tasks_pending_tasks") is None:
        return
    history = list(st.session_state.get("tasks_chat_history", []))
    history.append(
        {"role": "user", "content": "（組長沒有套用這次的修改）"}
    )
    st.session_state["tasks_chat_history"] = history
    st.session_state["tasks_pending_tasks"] = None


def _clear_tasks_chat():
    st.session_state["tasks_chat_history"] = []
    st.session_state["tasks_pending_tasks"] = None


def _confirm_completed_deletions():
    delete_ids = set(st.session_state.get("tasks_pending_delete_ids", []))
    if not delete_ids:
        return
    remaining = [
        task
        for task in st.session_state.get("tasks", [])
        if task.get("id") not in delete_ids
    ]
    update_tasks(remaining)
    st.session_state["tasks_pending_delete_ids"] = []
    st.toast("已刪除任務")


def _as_date(value):
    if isinstance(value, str):
        value = value.strip()
    if value is None or value is pd.NaT or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value:
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    try:
        if pd.isna(value):
            return None
        return pd.Timestamp(value).date()
    except (TypeError, ValueError):
        return None


# 表格空值在 Streamlit 會顯示「None」，所以會留空的工時與截止日改用文字欄（spec 15.5）
def _parse_hours(value):
    """（內部用）表格裡的工時文字轉成 0.5–20 的 float；空白或看不懂時回傳 None。"""
    try:
        return min(20.0, max(0.5, float(value)))
    except (TypeError, ValueError):
        return None

def _attachment_data(uploaded_files):
    text_parts = []
    images = []
    messages = []
    for uploaded_file in uploaded_files or []:
        filename = uploaded_file.name
        file_data = uploaded_file.getvalue()
        extension = Path(filename).suffix.lower()
        if extension in (".png", ".jpg", ".jpeg"):
            if len(images) >= 3:
                messages.append(f"{filename} 未送出：圖片最多 3 張")
                continue
            if len(file_data) > 4 * 1024 * 1024:
                messages.append(f"{filename} 未送出：圖片不可超過 4 MB")
                continue
            mime_type = "image/png" if extension == ".png" else "image/jpeg"
            images.append((mime_type, file_data))
            continue
        text, error_message = extract_text(filename, file_data)
        if error_message:
            messages.append(error_message)
        elif text:
            text_parts.append(text)

    combined_text = "\n\n".join(text_parts)
    if len(combined_text) > 8000:
        combined_text = combined_text[:8000]
        messages.append("附件文字太長，只送出前 8,000 字")
    return combined_text, images, messages


def _skill_counts(members):
    counts = {}
    for member in members:
        if not member.get("active", True):
            continue
        for skill in member.get("skills", []):
            counts[skill] = counts.get(skill, 0) + 1
    return counts


def _new_task_from_row(row, task_id):
    task = dict(_DEFAULT_TASK_FIELDS)
    task["depends_on"] = []
    task.update(
        {
            "id": task_id,
            "title": row["title"].strip(),
            "est_hours": row["est_hours"],
            "category": row.get("category") or None,
            "due_date": (
                row["due_date"].isoformat()
                if row.get("due_date") is not None
                else None
            ),
            "locked": bool(row.get("locked", False)),
        }
    )
    return task


def _merge_generated_tasks(existing, generated, mode):
    merged = merge_ai_tasks(existing, generated, mode)
    existing_by_id = {task.get("id"): task for task in existing}
    generated_by_title = {task["title"]: task for task in generated}
    additions = []
    for candidate in merged:
        task_id = candidate.get("id")
        if task_id in existing_by_id:
            additions.append(dict(existing_by_id[task_id]))
            continue
        task = dict(_DEFAULT_TASK_FIELDS)
        task["depends_on"] = []
        task.update(candidate)
        task.update(generated_by_title.get(candidate.get("title"), {}))
        task.update(
            {
                "est_source": "ai",
                "assignee": candidate.get("assignee"),
                "locked": candidate.get("locked", False),
                "status": candidate.get("status", "todo"),
                "actual_hours": candidate.get("actual_hours"),
                "due_date": candidate.get("due_date"),
                "group": candidate.get("group"),
                "depends_on": candidate.get("depends_on", []),
            }
        )
        additions.append(task)
    if mode == "add":
        additions = [dict(task) for task in existing] + [
            task for task in additions if task.get("id") not in existing_by_id
        ]
    # AI 標成每個人都要做的任務，直接複製給每位參與的組員並固定（spec 4.6、5.4）
    all_ids = [task["id"] for task in additions if task.pop("all_members", False)]
    active_ids = [m["id"] for m in st.session_state.get("members", []) if m.get("active", True)]
    for task_id in all_ids:
        additions = copy_task_for_all(additions, task_id, active_ids)
    return additions


def render_tasks_tab():
    """畫出分頁 1：專題描述、AI 任務工具與任務表（spec 3.1）。
    輸入：無（從 st.session_state 讀資料）
    輸出：無
    """
    project = st.session_state.get("project", {})
    members = st.session_state.get("members", [])
    tasks = st.session_state.get("tasks", [])
    settings = st.session_state.get("settings", {})
    ai_enabled = settings.get("ai_enabled", False)
    ai_running = st.session_state.get("tasks_ai_running", False)
    ai_disabled = not ai_enabled or ai_running

    st.subheader("任務")
    if "tasks_description" not in st.session_state:
        st.session_state["tasks_description"] = project.get("description", "")
    description = st.text_area("專題描述", key="tasks_description")
    project["description"] = description
    if len(description.strip()) < 15:
        st.caption("描述越具體，AI 拆的任務越貼近你們的專題")

    if not tasks:
        st.info("還沒有任務：按「AI 拆任務」自動產生，或直接在下方表格輸入。")

    uploaded_files = st.file_uploader(
        "上傳專題相關檔案（png、jpg、txt、pdf、pptx，可多選）",
        type=["png", "jpg", "jpeg", "txt", "pdf", "pptx"],
        accept_multiple_files=True,
        key="tasks_attachments",
    )
    attachment_text, attachment_images, attachment_messages = _attachment_data(
        uploaded_files
    )
    st.session_state["tasks_attachment_text"] = attachment_text
    st.session_state["tasks_attachment_images"] = attachment_images
    for message in attachment_messages:
        st.warning(message)

    project_start = _as_date(project.get("start"))
    project_deadline = _as_date(project.get("deadline"))
    out_of_period = []
    for task in tasks:
        due_date = _as_date(task.get("due_date"))
        if due_date is not None and (
            project_start is None
            or project_deadline is None
            or not project_start <= due_date <= project_deadline
        ):
            out_of_period.append(task.get("title", "未命名任務"))
    for title in out_of_period:
        st.warning(f"{title}的截止日不在專題期間內")

    if "tasks_ai_running" not in st.session_state:
        st.session_state["tasks_ai_running"] = False

    def run_split(mode):
        if st.session_state.get("tasks_ai_running", False):
            return
        current_project = st.session_state.get("project", {})
        current_members = st.session_state.get("members", [])
        current_tasks = st.session_state.get("tasks", [])
        try:
            deadline_value = current_project.get("deadline", "")
            deadline_date = date.fromisoformat(deadline_value)
        except (TypeError, ValueError):
            st.error("請先設定有效的截止日期")
            return
        weeks = max(1, math.ceil((deadline_date - date.today()).days / 7))
        # 補充模式連工時一起送，讓 AI 估新任務時和現有任務的尺度一致（spec 5.3）
        existing_titles = [
            {"title": task.get("title", ""), "est_hours": task.get("est_hours")}
            for task in current_tasks
        ]
        if mode == "replace":
            existing_titles = []
        st.session_state["tasks_ai_running"] = True
        try:
            with st.spinner("AI 處理中…"):
                generated, messages = split_tasks_with_ai(
                    current_project.get("description", ""),
                    deadline_value,
                    sum(member.get("active", True) for member in current_members),
                    weeks,
                    _skill_counts(current_members),
                    existing_titles,
                    st.session_state.get("tasks_attachment_text", ""),
                    st.session_state.get("tasks_attachment_images", []),
                    mode,
                    current_project.get("start"),
                )
            for message in messages:
                st.warning(message)
            if generated:
                merged = _merge_generated_tasks(current_tasks, generated, mode)
                if merged != current_tasks:
                    update_tasks(merged, undo_label="AI 拆任務")
                    st.toast("已完成 AI 拆任務")
                    st.rerun()
        finally:
            st.session_state["tasks_ai_running"] = False

    # 對話框只在按下按鈕的那次打開；取消要重跑整個畫面才會關掉（spec 3.1）
    @st.dialog("AI 拆任務")
    def choose_split_mode():
        mode_label = st.radio(
            "選擇拆解方式",
            ["補充缺少的任務", "全部重新拆"],
            index=0,
            key="tasks_split_mode",
        )
        if mode_label == "全部重新拆":
            removable = [
                task
                for task in tasks
                if not task.get("locked") and task.get("status") != "done"
            ]
            kept = [task for task in tasks if task not in removable]
            if removable:
                st.markdown("以下任務會被刪除：\n" + "\n".join(f"- {task.get('title', '')}" for task in removable))
            # 固定與已完成的任務不會被刪（spec 5.4），列出來免得組長以為漏掉
            if kept:
                st.markdown(
                    "以下任務會保留：\n"
                    + "\n".join(
                        f"- {task.get('title', '')}（{'已完成' if task.get('status') == 'done' else '已固定'}）"
                        for task in kept
                    )
                )
        confirm_label = (
            "開始補充"
            if mode_label == "補充缺少的任務"
            else "確認並重新拆任務"
        )
        confirm_column, cancel_column = st.columns(2)
        if confirm_column.button(
            confirm_label,
            type="primary",
            disabled=ai_disabled,
            key="tasks_split_confirm",
            width="stretch",
        ):
            run_split("add" if mode_label == "補充缺少的任務" else "replace")
        if cancel_column.button("取消", key="tasks_split_cancel", width="stretch"):
            st.rerun()

    if st.button("AI 拆任務", disabled=ai_disabled, key="tasks_split_button"):
        if tasks:
            choose_split_mode()
        else:
            run_split("replace")

    tasks = st.session_state.get("tasks", [])
    tasks_by_id = {task.get("id"): task for task in tasks}
    display_tasks = sorted(
        tasks,
        key=lambda task: (
            _as_date(task.get("due_date")) is None,
            _as_date(task.get("due_date")) or date.max,
        ),
    )
    name_by_id = {member.get("id"): member.get("name", "") for member in st.session_state.get("members", [])}
    rows = []
    for task in display_tasks:
        due_date = _as_date(task.get("due_date"))
        rows.append(
            {
                "id": task.get("id"),
                "title": task.get("title", ""),
                "est_hours": "" if task.get("est_hours") is None else f"{task['est_hours']:g}",
                # 工時留空顯示「待估」、AI 估的標「AI 估計」（spec 3.1）
                "ai": "待估" if task.get("est_hours") is None else ("AI 估計" if task.get("est_source") == "ai" else ""),
                "category": task.get("category") or "",
                "due_date": due_date.isoformat() if due_date else "",
                # 唯讀：全員參與的每一份名稱相同，要看負責人才分得出來
                "assignee": name_by_id.get(task.get("assignee"), ""),
                "locked": bool(task.get("locked", False)),
            }
        )

    editor_data = pd.DataFrame(
        rows,
        columns=[
            "id",
            "title",
            "est_hours",
            "ai",
            "category",
            "due_date",
            "assignee",
            "locked",
        ],
    )
    # 表格右上方的「返回上一步」「取消返回」，和其他表格共用同一份歷史（spec 3.1）
    render_undo_buttons("tasks")
    task_editor = st.data_editor(
        editor_data,
        column_order=[
            "title",
            "est_hours",
            "ai",
            "category",
            "due_date",
            "assignee",
            "locked",
        ],
        column_config={
            "id": None,
            "title": st.column_config.TextColumn("任務名稱", required=False),
            "est_hours": st.column_config.TextColumn(
                "工時",
                help="0.5–20 小時；空白＝待估",
                validate=r"^\s*(\d+(\.\d*)?)?\s*$",
            ),
            "ai": st.column_config.TextColumn(
                "備註",
                width="small",
                disabled=True,
            ),
            "category": st.column_config.SelectboxColumn(
                "類型",
                options=[""] + CATEGORIES,
            ),
            "due_date": st.column_config.TextColumn(
                "截止日",
                help="例如 2026-12-20；空白＝沒有截止日",
                validate=r"^\s*(\d{4}-\d{2}-\d{2})?\s*$",
            ),
            "assignee": st.column_config.TextColumn(
                "負責人",
                help="到「分配與指標」分頁指派或修改",
                disabled=True,
            ),
            "locked": st.column_config.CheckboxColumn("固定"),
        },
        hide_index=True,
        num_rows="dynamic",
        key="tasks_editor_" + str(st.session_state.get("tasks_version", 0)),
    )
    st.caption(
        "在最下面的空白列輸入即可新增；勾選最左側方格後按 Delete 或垃圾桶刪除。"
    )

    edited_rows = task_editor.to_dict("records")
    updated_tasks = []
    edited_ids = set()
    ids_for_new_tasks = list(tasks)
    blank_title_found = False
    for row in edited_rows:
        task_id = row.get("id")
        title = row.get("title")
        if not isinstance(title, str) or not title.strip():
            if task_id in tasks_by_id:
                updated_tasks.append(dict(tasks_by_id[task_id]))
                edited_ids.add(task_id)
            elif any(row.get(field) not in (None, "") for field in ("est_hours", "category", "due_date")):
                blank_title_found = True
            continue
        original = tasks_by_id.get(task_id)
        if original is None:
            task_id = next_task_id(ids_for_new_tasks)
            ids_for_new_tasks.append({"id": task_id})
            due_date = _as_date(row.get("due_date"))
            hours = _parse_hours(row.get("est_hours"))
            updated_tasks.append(
                _new_task_from_row(
                    {
                        **row,
                        "title": title,
                        "est_hours": hours,
                        "due_date": due_date,
                    },
                    task_id,
                )
            )
            continue

        updated = dict(original)
        updated["title"] = title.strip()
        hours = _parse_hours(row.get("est_hours"))
        if hours != original.get("est_hours"):
            updated["est_source"] = "manual"
        updated["est_hours"] = hours
        updated["category"] = row.get("category") or None
        due_date = _as_date(row.get("due_date"))
        updated["due_date"] = due_date.isoformat() if due_date else None
        updated["locked"] = bool(row.get("locked", False))
        updated_tasks.append(updated)
        edited_ids.add(task_id)

    deleted_tasks = [
        task for task in tasks if task.get("id") not in edited_ids
    ]
    completed_deleted = [
        task for task in deleted_tasks if task.get("status") == "done"
    ]
    if completed_deleted:
        pending_ids = [task.get("id") for task in completed_deleted]
        st.session_state["tasks_pending_delete_ids"] = pending_ids
        for task in completed_deleted:
            st.warning(f"{task.get('title', '')}已完成，確定要刪除嗎？")
        updated_tasks.extend(dict(task) for task in completed_deleted)

    if blank_title_found:
        st.warning("名稱空白的列不會新增；其他任務的修改已照常寫入")
    # 表格依截止日排序顯示，寫回時保持原本的順序（新任務放最後），只是排序不同不算修改
    original_order = {task.get("id"): index for index, task in enumerate(tasks)}
    updated_tasks.sort(key=lambda task: original_order.get(task.get("id"), len(original_order)))
    if updated_tasks != tasks:
        update_tasks(updated_tasks)
        st.toast("已儲存任務")
        st.rerun()

    tasks = st.session_state.get("tasks", [])
    pending_deletions = st.session_state.get("tasks_pending_delete_ids", [])
    if pending_deletions:
        st.button(
            "確定刪除",
            key="tasks_confirm_completed_delete",
            on_click=_confirm_completed_deletions,
        )

    unestimated_tasks = [
        task for task in tasks if task.get("est_hours") is None
    ]
    if unestimated_tasks:
        estimate_disabled = ai_disabled
        if st.button(
            "AI 估計工時",
            disabled=estimate_disabled,
            key="tasks_estimate_button",
        ):
            st.session_state["tasks_ai_running"] = True
            try:
                with st.spinner("AI 處理中…"):
                    # 送專題背景（組員、已有工時的任務）與附件文字，AI 才有估計的尺度（spec 5.3）
                    estimates, messages = estimate_hours_with_ai(
                        project.get("description", ""),
                        [task.get("title", "") for task in unestimated_tasks],
                        build_chat_context(
                            project,
                            st.session_state.get("members", []),
                            tasks,
                            st.session_state.get("capacities", {}),
                            date.today().isoformat(),
                        ),
                        st.session_state.get("tasks_attachment_text", ""),
                    )
                for message in messages:
                    st.warning(message)
                if estimates:
                    updated = []
                    for task in tasks:
                        copy = dict(task)
                        if (
                            copy.get("est_hours") is None
                            and copy.get("title") in estimates
                        ):
                            copy["est_hours"] = estimates[copy["title"]]
                            copy["est_source"] = "ai"
                        updated.append(copy)
                    if updated != tasks:
                        update_tasks(updated, undo_label="AI 估計工時")
                        st.toast("已估計待估工時")
                        st.rerun()
            finally:
                st.session_state["tasks_ai_running"] = False

    tasks = st.session_state.get("tasks", [])
    if tasks:
        labels = {
            task["id"]: f"{task['id']}：{task.get('title', '')}"
            for task in tasks
        }
        if "tasks_selected_task" not in st.session_state:
            st.session_state["tasks_selected_task"] = tasks[0]["id"]
        selected_id = st.session_state["tasks_selected_task"]
        if selected_id not in labels:
            selected_id = tasks[0]["id"]
            st.session_state["tasks_selected_task"] = selected_id
        split_column, count_column, split_button_column, all_button_column = st.columns(
            [3, 1, 1, 1], vertical_alignment="bottom"
        )
        selected_id = split_column.selectbox(
            "選擇任務",
            options=list(labels),
            format_func=lambda task_id: labels[task_id],
            key="tasks_selected_task",
        )
        if "tasks_split_parts" not in st.session_state:
            st.session_state["tasks_split_parts"] = 2
        parts = count_column.number_input(
            "拆成幾份",
            min_value=2,
            max_value=6,
            step=1,
            key="tasks_split_parts",
            disabled=ai_running,
        )
        if split_button_column.button(
            "拆開",
            help="把選的任務平均拆成幾份，之後可以分給不同人",
            key="tasks_split_action",
            disabled=ai_running,
        ):
            selected_task = next(
                task for task in tasks if task.get("id") == selected_id
            )
            if (
                selected_task.get("est_hours") is None
                or selected_task.get("status") == "done"
            ):
                st.warning("待估或已完成的任務不能拆分")
            else:
                split_result = split_task(tasks, selected_id, int(parts))
                if split_result == tasks:
                    st.warning("此任務目前無法拆分，請確認工時及拆分人數")
                else:
                    update_tasks(split_result, undo_label="拆分任務")
                    st.toast("已拆分任務")
                    st.rerun()
        if all_button_column.button(
            "全員參與",
            key="tasks_copy_for_all",
            disabled=ai_running,
        ):
            active_member_ids = [
                member["id"]
                for member in members
                if member.get("active", True)
            ]
            copied = copy_task_for_all(tasks, selected_id, active_member_ids)
            if copied == tasks:
                st.warning("此任務目前無法設為全員參與")
            else:
                update_tasks(copied, undo_label="全員參與")
                st.toast("已建立全員參與任務")
                st.rerun()

    if "tasks_chat_history" not in st.session_state:
        st.session_state["tasks_chat_history"] = []
    if "tasks_pending_tasks" not in st.session_state:
        st.session_state["tasks_pending_tasks"] = None
    with st.expander("請 AI 修改任務", key="tasks_chat_expander"):
        for item in st.session_state.get("tasks_chat_history", []):
            with st.chat_message(item.get("role", "assistant")):
                st.write(item.get("content", ""))

        pending_tasks = st.session_state.get("tasks_pending_tasks")
        if pending_tasks is not None:
            current_by_id = {
                task.get("id"): task
                for task in st.session_state.get("tasks", [])
            }
            pending_by_id = {task.get("id"): task for task in pending_tasks}
            added = [
                task for task in pending_tasks
                if task.get("id") not in current_by_id
            ]
            deleted = [
                task for task in st.session_state.get("tasks", [])
                if task.get("id") not in pending_by_id
            ]
            changed = [
                (current_by_id[task_id], task)
                for task_id, task in pending_by_id.items()
                if task_id in current_by_id
                and (
                    current_by_id[task_id].get("title") != task.get("title")
                    or current_by_id[task_id].get("est_hours")
                    != task.get("est_hours")
                )
            ]
            st.write("修改預覽：")
            for task in added:
                st.write(f"新增：{task.get('title')}（{task.get('est_hours')} 小時）")
            for task in deleted:
                suffix = "（已完成）" if task.get("status") == "done" else ""
                st.write(f"刪除：{task.get('title')}{suffix}")
            for old, new in changed:
                st.write(
                    f"修改：{old.get('title')}（{old.get('est_hours')} 小時）"
                    f"→ {new.get('title')}（{new.get('est_hours')} 小時）"
                )
            apply_column, discard_column = st.columns(2)
            apply_column.button(
                "套用",
                key="tasks_chat_apply",
                on_click=_apply_pending_tasks,
            )
            discard_column.button(
                "不要",
                key="tasks_chat_discard",
                on_click=_discard_pending_tasks,
            )

        if st.button("清除對話", key="tasks_chat_clear", on_click=_clear_tasks_chat):
            pass
        chat_disabled = ai_disabled or st.session_state.get(
            "tasks_pending_tasks"
        ) is not None
        message = st.chat_input(
            "輸入想修改任務的要求",
            key="tasks_chat_input",
            disabled=chat_disabled,
        )
        if message:
            st.session_state["tasks_ai_running"] = True
            history = list(st.session_state.get("tasks_chat_history", []))
            history.append({"role": "user", "content": message})
            try:
                with st.spinner("AI 處理中…"):
                    context = build_chat_context(
                        project,
                        members,
                        tasks,
                        st.session_state.get("capacities", {}),
                        date.today().isoformat(),
                    )
                    reply, proposed_tasks = chat_about_tasks(
                        history,
                        context,
                        tasks,
                        message,
                        st.session_state.get("tasks_attachment_text", ""),
                    )
                history.append({"role": "assistant", "content": reply})
                st.session_state["tasks_chat_history"] = history
                if proposed_tasks is not None:
                    st.session_state["tasks_pending_tasks"] = proposed_tasks
            finally:
                st.session_state["tasks_ai_running"] = False
            # 對話紀錄與修改預覽畫在輸入框上方，要重跑一次才看得到這次的回覆
            st.rerun()
