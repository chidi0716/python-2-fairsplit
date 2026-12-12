# FairSplit 公平分工引擎

讓大學小組看到「誰的負擔超過他的可用時間」，並取得分工建議。

國立中央大學「程式設計-Python」期末專題。完整規格見 [`docs/spec.md`](docs/spec.md)。

## 功能

給小組組長（或負責分工的那一位）使用：

1. **任務拆解與編輯**：AI 把專題描述（可附上課程公告、截圖、PDF、PPT）拆成任務、估工時並標類型；組長可逐項修改，工時留空可讓 AI 補估，也能拆給多人或設為全員參與，或直接對 AI 說要怎麼改。
2. **可用時間與自動分配**：每人填每週可用小時與擅長項目（留空就以有填者的平均估算，其他人時間不夠時改成分擔做不完的工時），程式用貪心法分配：每人總工時盡量平均、不超過自己的可用時間，擅長的任務先分給擅長的人（他的總工時不超過平均分配量加 2 小時），分完後有人超過可用時間或工時差距太大時，再移動或互換任務；可手動改負責人並固定，也能復原。
3. **公平指標與進度**：一句白話總結、每人總工時與負載率（附算式）、工作量佔比與時間佔比、依人查看，不做排名；分工結果可一鍵複製貼到群組。專題進行中回來更新狀態與實際工時，有人請假或進度落後時，只做最少變動的重排。

AI 只負責拆任務、估工時、解析可用時間與回答問題；分配與所有指標都由 Python 計算，可以手算驗證，AI 的修改要按「套用」才會寫入。

> 目前版本為規格 v2.2（2026-12-08），上述功能都已完成，並跑過全功能驗證（極端情況、隨機分配與 AI 對話情境）；完整規則見 spec 第 3、4 節。

## 環境需求

- Python 3.10 以上
- Streamlit 1.48 以上（由 `requirements.txt` 安裝）

## 安裝

```bash
git clone https://github.com/chidi0716/python-2-fairsplit.git
cd python-2-fairsplit
python -m venv .venv
```

啟用虛擬環境：

- Windows：`.venv\Scripts\activate`
- macOS／Linux：`source .venv/bin/activate`

安裝套件：

```bash
pip install -r requirements.txt
```

## AI 設定（選用）

不設定也能使用：AI 按鈕會失效，改用手動輸入完成全部流程。

1. 複製範本：Windows 用 `copy .env.example .env`，macOS／Linux 用 `cp .env.example .env`。
2. 填入 `.env` 的三個值（使用 Google Gemini API 免費額度，D 於 11/27 實測選定）：

| 服務 | `AI_BASE_URL` | `AI_MODEL` | `AI_API_KEY` 取得方式 |
|---|---|---|---|
| Google AI Studio | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.1-flash-lite` | 在 Google AI Studio 建立 API 金鑰 |

使用 AI 功能時，專題描述、上傳的檔案與圖片、任務、組員姓名與擅長項目、可用時間描述會原樣送到 Google Gemini（不做去識別化）。Gemini API 的條款要求使用者年滿 18 歲；免費額度送出的內容，Google 可能用於改進其產品，圖片與檔案請先裁掉不想送出的內容。

- 免費額度有每分鐘次數限制；看到「AI 免費額度暫時用完」時，等一分鐘再試即可。
- 上傳檔案時，附件文字最多送出 8,000 字，圖片最多 3 張、每張 4 MB。
- 告知內容更新後（例如這次改成會送出組員姓名），已經同意過的人下次開啟時會再看到一次彈窗。

`.env` 已列入 `.gitignore`，**不要 commit，也不要貼給別人**。

## 執行

在專案根目錄執行：

```bash
streamlit run app.py
```

資料會自動存在 `data/`。側欄可以隨時下載備份、還原備份，或按「新專題」清空；刪除 `data/` 裡的 JSON 檔也能清除全部資料。想先看看效果，可以用側欄「試用範例」載入 4 人小組的範例（會覆蓋目前資料）：「只有專題說明與組員」已填好時數與擅長項目（其中一人時數留空，示範沒填的情況），從 AI 拆任務開始；「剛開始分工」是通識課期末報告「AI 對大學學習的影響」，已有 10 個章節任務、1 個全員上台的任務與每人的可用時間、擅長項目（有人時間較少），「專題進行中（第 2 週）」可以試追進度、低估提醒與重排建議。

## 測試

在專案根目錄執行全部測試：

```bash
python run_tests.py
```

單獨執行某人的測試，例如 A：

```bash
python -m tests.test_a
```

## 檔案說明

| 路徑 | 內容 | 負責 |
|---|---|---|
| `app.py` | 主程式：初始化、側欄、分頁、告知彈窗、自動存檔 | A |
| `.streamlit/config.toml` | 關閉 Streamlit 的匿名使用統計 | A |
| `logic/storage.py` | 讀寫 JSON | A |
| `logic/members.py` | 組員 id、刪除組員、解析貼上的姓名 | A |
| `logic/export.py` | 備份、讀檔相容、純文字摘要、AI 對話的專題背景（v2.0 新增） | A |
| `logic/capacity.py` | 有效時數、可用天數與可用工時 | B |
| `logic/validators.py` | 可用時間與日期的驗證 | D |
| `logic/planner.py` | 排序、分配與重排 | B |
| `logic/task_ops.py` | 任務 id、類型清單、拆分、協作與合併 AI 任務 | B |
| `logic/fairness.py` | 負載率、公平指標、完成率、佔比與總負擔 | C |
| `ai/client.py` | 共用的 AI 呼叫與回應解析 | D |
| `ai/tasks.py` | AI 拆任務、估工時、驗證與重排說明 | D |
| `ai/availability.py` | AI 解析可用時間 | D |
| `ai/files.py` | 從上傳檔案取出文字（v2.0 新增） | D |
| `ai/chat.py` | 任務對話與分工意見（可提出換人建議，v2.0 新增） | D |
| `ui/guide.py` | 使用教學（v2.0 新增） | A |
| `ui/tasks.py` | 分頁 1「任務」 | D |
| `ui/availability.py` | 分頁 2「可用時間」 | A |
| `ui/assign.py` | 分頁 3 上半：分配、依人查看、摘要 | A |
| `ui/metrics.py` | 分頁 3 下半：圖表與指標 | C |
| `ui/state.py` | 共用狀態寫入（`update_tasks`）、復原、重算可用工時 | A |
| `ui/reassign.py` | 分頁 3：追進度與重排 | A |
| `tests/test_a.py`～`test_d.py` | 各人的驗收案例 | A～D |
| `run_tests.py` | 依序執行四個測試檔 | B |
| `data/demo/` | Demo 與開發用的範例資料（v2.2 起由 A 更新） | B |
| `docs/ai-log.md` | AI 協作紀錄目錄 | A |
| `docs/ai-log/A.md`～`D.md` | 各人的 AI 協作紀錄 | 各人 |
| `docs/interviews.md` | 去識別化訪談紀錄 | D |
| `docs/trials.md` | 試用紀錄與 7.2 判準結果 | C |

組員：A 林其棣、B 董謙耀、C 鄭勤翰、D 黃政捷。

## 開發流程

- `main` 只放能執行的版本；組員不直接 commit 到 `main`（規格、函式空殼與 A 的整合修改由 A 直接更新）。
- 每人在 `feat-<組員代號>-<功能>` 分支開發，例如 `feat-B-assign`。
- 每完成一個函式就發 Pull Request，自己確認過後由 A 審查、合併。
- 發 PR 前先執行 `python run_tests.py`，全部通過才發。
- commit 訊息用中文寫「做了什麼」，例如「新增 gini 函式與案例 1、2 測試」。
- 每個檔案開頭的註解寫著負責人；需要時其他組員也可以修改。
- 函式名稱、參數與回傳型別以 `docs/spec.md` 第 16 節為準；要改函式表、資料格式或共用 key，向 A 提出，由 A 決定並更新 spec、通知受影響的組員。
- 程式以外的成果（訪談紀錄、試用紀錄、AI 實測、AI 協作紀錄）也寫進 `docs/`，由負責人自己 commit。
- 用 AI 程式助手時，提示詞開頭貼上 `docs/spec.md` 第 13 節的「固定前提」。

## AI 協助標示

本專題有兩種 AI，用途不同：

- **作品內的 AI**：執行時呼叫 Google Gemini API，負責拆任務、估工時、解析可用時間、回答分工問題與說明重排原因（見「AI 設定」）。分配與所有指標都由 Python 計算，不經過 AI。
- **開發用的 AI 程式助手**：組員寫程式與文件時使用。下表列出每人使用的工具與協助範圍。

| 組員 | 負責的檔案 | 使用的工具 | AI 協助的部分 | 組員自己做的部分 |
|---|---|---|---|---|
| A 林其棣 | `app.py`、`logic/storage.py`、`logic/members.py`、`logic/export.py`、`ui/guide.py`、`ui/state.py`、`ui/availability.py`、`ui/assign.py`、`ui/reassign.py`、`tests/test_a.py`、`docs/spec.md`、`README.md` | Claude、Claude Code | 規格書撰寫與修訂、上述程式與測試的初稿、審查組員分支、畫面自動測試、全功能驗證；v2.2 規則修改（分配、白話總結、重排選人、分工意見提示詞，改到 `logic/planner.py`、`logic/fairness.py`、`ai/chat.py`、`tests/test_c.py`）與試用範例 | 需求與設計決定（例如刪除組員後的處理、第二版與 v2.1、v2.2 的規則）、審查與合併所有 PR、決定規格變更 |
| B 董謙耀 | `logic/capacity.py`、`logic/planner.py`、`logic/task_ops.py`、`run_tests.py`、`data/demo/`、`tests/test_b.py` | GitHub Copilot | 上述程式、測試與範例資料的初稿 | 對照規格與驗收案例檢查結果、依審查意見修正 |
| C 鄭勤翰 | `logic/fairness.py`、`ui/metrics.py`、`tests/test_c.py`、`docs/trials.md` | GitHub Copilot | 上述程式與測試的初稿、試用紀錄表格 | 試用與判準結果記錄、檢查畫面與規格是否一致 |
| D 黃政捷 | `ai/`、`logic/validators.py`、`ui/tasks.py`、`tests/test_d.py`、`docs/interviews.md` | GitHub Copilot | 上述程式與測試的初稿 | AI 供應商實測（準備正確答案、評分與計時）、訪談 2 位並整理紀錄 |

- 所有程式都經過負責人檢查，並以 `python run_tests.py` 執行 spec 第 17 節的驗收案例；案例的預期結果都已手算，寫在規格書裡，不是看程式跑出什麼就填什麼。
- 訪談內容、試用結果與 AI 實測的數字都由組員實際取得，不讓 AI 編寫（spec 第 10 節）。
- 每次使用 AI 的提問、AI 的產出與組員的判斷見 [`docs/ai-log.md`](docs/ai-log.md)，每人一個檔案，放在 `docs/ai-log/`。
