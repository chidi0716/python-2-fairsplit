# FairSplit 公平分工引擎

讓大學小組看到「誰的負擔超過他的可用時間」，並取得分工建議。

國立中央大學「程式設計-Python」期末專題。完整規格見 [`docs/spec.md`](docs/spec.md)。

## 功能

1. **任務拆解與編輯**：AI 把專題描述拆成任務並估工時，組員可逐項修改、新增、刪除與拆分。
2. **可用時間與自動分配**：每人填每週可用小時與不可用日期（也可用一句話描述，由 AI 解析），程式依負載率用貪心法分配任務，可手動改指派並鎖定。
3. **公平指標與進度**：顯示每人的負載率（附算式）、最大最小比、超載提示與完成率，不做排名。
4. **進度重排（第二版）**：判斷進度是否落後，依剩餘可用工時建議重排未完成任務，並排顯示前後指標，按「採用」才寫入；可請 AI 用白話說明重排原因。任務完成後填實際工時，可看到每人「過去平均多花／少花幾 %」。

AI 只負責拆任務、解析可用時間與說明重排原因；分配與所有指標都由 Python 計算，可以手算驗證。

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

Gemini API 的條款要求使用者年滿 18 歲；免費額度送出的內容，Google 可能用於改進其產品，請勿輸入個人資料。

`.env` 已列入 `.gitignore`，**不要 commit，也不要貼給別人**。

## 執行

在專案根目錄執行：

```bash
streamlit run app.py
```

資料會自動存在 `data/`，刪除 `data/` 裡的 JSON 檔即可清除全部資料。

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
| `logic/members.py` | 組員 id 與刪除組員 | A |
| `logic/capacity.py` | 可用天數與可用工時 | B |
| `logic/validators.py` | 可用時間與日期的驗證 | D |
| `logic/planner.py` | 排序與分配 | B |
| `logic/task_ops.py` | 任務 id、拆分與合併 AI 任務 | B |
| `logic/fairness.py` | 負載率、公平指標與完成率 | C |
| `ai/client.py` | 共用的 AI 呼叫與姓名遮蔽 | D |
| `ai/tasks.py` | AI 拆任務與驗證 | D |
| `ai/availability.py` | AI 解析可用時間 | D |
| `ui/tasks.py` | 分頁 1「任務」 | D |
| `ui/availability.py` | 分頁 2「可用時間」 | A |
| `ui/assign.py` | 分頁 3 上半：分配按鈕與指派表 | A |
| `ui/metrics.py` | 分頁 3 下半：圖表與指標 | C |
| `ui/state.py` | 共用狀態寫入（`update_tasks`） | A |
| `ui/reassign.py` | 第二版：重排建議 | A |
| `tests/test_a.py`～`test_d.py` | 各人的驗收案例 | A～D |
| `run_tests.py` | 依序執行四個測試檔 | B |
| `data/demo/` | Demo 與開發用的範例資料 | B |
| `docs/ai-log.md` | AI 協作紀錄目錄 | A |
| `docs/ai-log/A.md`～`D.md` | 各人的 AI 協作紀錄 | 各人 |
| `docs/interviews.md` | 去識別化訪談紀錄 | C |
| `docs/trials.md` | 試用紀錄與 7.2 判準結果 | C |

組員：A 林其棣、B 董謙耀、C 鄭勤翰、D 黃政捷。

## 開發流程

- `main` 只放能執行的版本，不直接 commit 到 `main`。
- 每人在 `feat-<組員代號>-<功能>` 分支開發，例如 `feat-B-assign`。
- 每完成一個函式就發 Pull Request，至少一位其他組員看過再合併。
- 發 PR 前先執行 `python run_tests.py`，全部通過才發。
- commit 訊息用中文寫「做了什麼」，例如「新增 gini 函式與案例 1、2 測試」。
- 只修改自己負責的檔案；要改別人的檔案，先請負責人改。
- 函式名稱、參數與回傳型別以 `docs/spec.md` 第 16 節為準；要改函式表、資料格式或共用 key，向 A 提出，由 A 決定並更新 spec、通知受影響的組員。
- 程式以外的成果（訪談彙整、試用紀錄、AI 實測、AI 協作紀錄）也寫進 `docs/`，由負責人自己 commit。
- 用 AI 程式助手時，提示詞開頭貼上 `docs/spec.md` 第 13 節的「固定前提」。

## AI 協助標示

本專題有兩種 AI，用途不同：

- **作品內的 AI**：執行時呼叫 Google Gemini API，負責拆任務、解析可用時間與說明重排原因（見「AI 設定」）。分配與所有指標都由 Python 計算，不經過 AI。
- **開發用的 AI 程式助手**：組員寫程式與文件時使用。下表列出每人使用的工具與協助範圍。

| 組員 | 負責的檔案 | 使用的工具 | AI 協助的部分 | 組員自己做的部分 |
|---|---|---|---|---|
| A 林其棣 | `app.py`、`logic/storage.py`、`logic/members.py`、`ui/state.py`、`ui/availability.py`、`ui/assign.py`、`ui/reassign.py`、`tests/test_a.py`、`docs/spec.md`、`README.md` | Claude、Claude Code | 規格書撰寫與修訂、上述程式與測試的初稿、審查組員分支、畫面自動測試 | 需求與設計決定（例如刪除組員後的處理、第二版的規則）、審查與合併所有 PR、決定規格變更 |
| B 董謙耀 | `logic/capacity.py`、`logic/planner.py`、`logic/task_ops.py`、`run_tests.py`、`data/demo/`、`tests/test_b.py` | GitHub Copilot | 上述程式、測試與範例資料的初稿 | 對照規格與驗收案例檢查結果、依審查意見修正 |
| C 鄭勤翰 | `logic/fairness.py`、`ui/metrics.py`、`tests/test_c.py`、`docs/interviews.md`、`docs/trials.md` | GitHub Copilot | 上述程式與測試的初稿、試用紀錄表格 | 訪談彙整、試用與判準結果記錄、檢查畫面與規格是否一致 |
| D 黃政捷 | `ai/`、`logic/validators.py`、`ui/tasks.py`、`tests/test_d.py` | GitHub Copilot | 上述程式與測試的初稿 | AI 供應商實測（準備正確答案、評分與計時）、訪談紀錄整理 |

- 所有程式都經過負責人檢查，並以 `python run_tests.py` 執行 spec 第 17 節的驗收案例；案例的預期結果都已手算，寫在規格書裡，不是看程式跑出什麼就填什麼。
- 訪談內容、試用結果與 AI 實測的數字都由組員實際取得，不讓 AI 編寫（spec 第 10 節）。
- 每次使用 AI 的提問、AI 的產出與組員的判斷見 [`docs/ai-log.md`](docs/ai-log.md)，每人一個檔案，放在 `docs/ai-log/`。
