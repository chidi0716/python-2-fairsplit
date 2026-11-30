# 備份、讀檔相容、純文字摘要（負責：A）
# 規格：docs/spec.md 第 16 節，函式名稱、參數與回傳型別須完全一致。
# v2.0 空殼：先回傳範例值，讓其他人可以先呼叫；由負責人換成真正的程式（spec 16.1）。


def normalize_data(project, members, tasks):
    """（v2.0 空殼）補齊欄位並把舊格式轉成新格式（spec 14）。
    輸入：project dict；members list；tasks list
    輸出：(project, members, tasks)
    """
    return project, members, tasks


def build_backup(project, members, tasks):
    """（v2.0 空殼）產生備份檔內容（spec 14）。
    輸入：project dict；members list；tasks list
    輸出：備份 JSON str
    """
    return "{}"


def parse_backup(text):
    """（v2.0 空殼）讀取備份檔（spec 14）。
    輸入：text 備份檔文字 str
    輸出：(資料 dict 或 None, 錯誤訊息 str 或 None)
    """
    return None, "備份還原尚未完成"


def format_summary(project, members, tasks, capacities, options):
    """（v2.0 空殼）產生貼到群組用的純文字分工摘要（spec 案例 40）。
    輸入：project dict；members list；tasks list；capacities 可用工時 dict；options 勾選項目 set
    輸出：str
    """
    return "（分工摘要尚未完成）"


def build_chat_context(project, members, tasks, capacities, today):
    """（v2.0 空殼）產生 AI 對話每次都要重送的專題背景（spec 5.3、案例 47）。
    輸入：project dict；members list；tasks list；capacities 可用工時 dict；today 今天日期 str
    輸出：str
    """
    return "（專題背景尚未完成）"
