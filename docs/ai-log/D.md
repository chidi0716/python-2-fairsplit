# AI 協作紀錄｜D 黃政捷

格式見 spec 10.2。只有本人修改與 commit，編號從 #1 起算。

## 紀錄 #1｜2026-11-25｜D 功能與離線測試｜Copilot

- **我的提問**：
  > 先實作 D 的功能和離線測試：規格中的案例 5、8、10、11、16 可用預先準備的 AI 回應或一般輸入測，不必真的呼叫 API；分工見 spec.md 第 16.2 節，測試說明在 spec.md 第 17 節。做這邊
  >
  > 依 5.3 實作。project_type、member_level 有填就放進提示詞，空字串時整行省略。spec 5.2 與 5.6 的「送給 AI 的內容」由 A 統一補上這兩項，你不要改 spec。測試直接照 5.3 寫，不必等 spec 改好
- **使用的技巧**：明確限定負責範圍，指定驗收案例與離線測試方式；遇到規格差異時先確認採用依據。
- **AI 幫了什麼**：實作 D 的 AI 呼叫、任務拆解與可用時間解析、任務分頁，以及案例 5、8、10、11、16 的離線測試；未呼叫真實 AI API。
- **我們的判斷**：依 5.3 寫提示詞，並請 A 統一 5.2／5.6 的說明；尚未進行真實 API 呼叫。
- **學到什麼**：即便有 AI 幫助，依然需要一些知識底子才能順利完成。

## 紀錄 #2｜2026-11-27｜修正任務來源與 AI 提示｜Copilot

- **我的提問**：
  > 任務表「來源」欄改成唯讀；工時與原任務不同時，程式自動把 est_source 改成 "manual"（spec 5.2）。
  >
  > generate_tasks 裡 st.warning 後接 st.rerun() 會讓訊息消失，案例 8 的「1 個任務格式錯誤已略過」看不到。直接按按鈕的路徑拿掉 st.rerun()；確認彈窗那條路把訊息先存起來，重跑後再顯示。
  >
  > parse_availability_with_ai：JSON 解析成功但 weekly_hours 為 null 時，回傳 {"weekly_hours": None, "unavailable_dates": [合法日期]} 和「請手動填寫每週可用小時」，不要整個回傳 None。只有非 JSON、連線失敗這類情況才回傳 None（spec 16.1）。案例 11 的測試一起調整。
  >
  > 改好、跑過 python -m tests.test_d 後再推；確認彈窗的 key confirm_ai_task_replacement 改成 tasks_confirm_ai（spec 15.2 新規則：ui 檔自用的 key 一律以檔名開頭）。先做這個部分。
- **使用的技巧**：依 spec 限定修改 D 負責的 AI 與任務分頁；用離線測試模擬 AI 回應及畫面互動，驗證直接生成與確認彈窗兩條路徑。
- **AI 幫了什麼**：修改可用時間解析，使每週工時缺漏時仍保留合法日期；讓來源欄唯讀，手動修改工時後標記為手動；避免直接拆任務時提示因重跑消失，並保存確認彈窗的提示；新增並調整 D 的案例測試。`python -m tests.test_d` 通過，未呼叫真實 AI API。
- **我們的判斷**：請 Copilot 幫忙修改程式中不符合規格的地方，讓資料更新和錯誤提示能正常運作。
- **學到什麼**：學到怎麼避免警告訊息消失，也知道當 AI 回傳的資料有缺漏時，還是可以保留正確的部分，不用全部丟掉。

## 紀錄 #3｜2026-11-27｜Gemini 供應商實測｜Copilot

- **我的提問**：
  > 引導我
  >
  > 我們因為github api 不可用了 所以直接選定gimini
- **使用的技巧**：使用合成測試資料、不在聊天中傳送 API 金鑰；先確認連線，再逐筆測可用時間解析與任務拆解，記錄結果和耗時。
- **AI 幫了什麼**：協助在本機檢查 `.env` 欄位存在且被 Git 忽略，並提供本機測試命令。Gemini 連線測試成功。5 句可用時間測試有 4 句符合預期（5.55、1.10、0.97、1.20 秒），1 句逾時 15.46 秒並回傳手動填寫提示，依規格列為失敗。3 段任務描述分別產生 10、9、11 個合法任務，耗時 12.27、1.90、2.14 秒；A、B、C、D 的整體合理度評分分別為 5、4、4、5，平均 4.5／5。GitHub Models 未能測試。11/30 後續實測確認 `.env` 的 `AI_MODEL` 為 `gemini-3.1-flash-lite`；帶 `reasoning_effort="minimal"` 的 Gemini 請求成功，未報錯。
- **我們的判斷**：因 GitHub Models API 不可用，直接選定 Gemini；任務合理度四人平均 4.5／5，但沒有完成兩家服務比較。
- **學到什麼**：我學到不能只測 AI 能不能連線，還要用多組預先準備的答案檢查解析正確性並記錄耗時；逾時也要如實算失敗。

## 紀錄 #4｜2026-11-30｜修正 Demo 載入時的舊輸入值｜Copilot

- **我的提問**：
  > 分頁 1 的三個輸入框同時傳入 `key` 和 `value=`，載入 Demo 清除 key 後仍可能被瀏覽器送回的舊值覆蓋。請依 spec 15.5 改成畫出元件前初始化 `st.session_state`，並讓無偏好負責人的任務表欄位顯示空白；將 D 測試中的 GitHub Models 設定改為 Gemini。補上 #3 的實測模型名稱及 `reasoning_effort="minimal"` 測試結果，跑 `python run_tests.py`，並實際操作 Streamlit 驗證 Demo 描述切換。
- **使用的技巧**：按 spec 15.5 初始化輸入元件狀態，新增回歸測試，執行完整測試套件並以瀏覽器操作驗證 Demo 載入流程。
- **AI 幫了什麼**：移除三個輸入元件的 `value=` 並在渲染前初始化對應的 session state；讓沒有偏好負責人的欄位顯示空白；將測試設定改為 Gemini；更新 #3 的實測資訊。`python run_tests.py` 全數通過；實際輸入舊描述並確認載入 Demo 後，描述切換為 Demo 內容。
- **我們的判斷**：因為 A 整合時發現「載入 Demo 資料」會被舊輸入值覆蓋存檔導致資料遺失，因此必須優先修正，同時一併處理任務表偏好負責人顯示 None 的介面問題，以及清除測試檔中已停用的 GitHub Models 設定以符合規格。我們依照 spec 15.5 移除輸入元件的 value= 參數，改在渲染前預先檢查並初始化 st.session_state 以避免狀態衝突，並同步修正顯示邏輯與 Gemini 測試資料。最後透過執行 python run_tests.py 確認單元測試全數通過，並實際啟動 streamlit run app.py 模擬輸入文字後載入 Demo 資料，確認欄位已成功切換為 Demo 內容且未被覆蓋。
- **學到什麼**：這次學到 Streamlit 元件不能同時塞 key 跟 value=，不然重繪時舊資料會把重設的內容蓋掉，要在畫出元件前先用 st.session_state 給初值才不會打架。另外也發現有些狀態殘留的 Bug 光靠跑單元測試測不出來，還是得親自開網頁點一遍流程才抓得到。

## 紀錄 #5｜2026-11-30｜AI 重排原因說明｜Copilot

- **我的提問**：
  > 依照 spec.md 的分工內容，幫我看哪些工作是我還沒做的。
- **使用的技巧**：先確認尚未完成的工作，再明確表示不受排程限制、直接完成目前可做的部分；以預先設定的 AI 回應驗證成功與失敗情境。
- **AI 幫了什麼**：實作 `explain_reassign_with_ai`，依重排前後的任務分配與公平指標產生說明提示；新增離線測試，驗證去識別代號、有效回應，以及 AI 失敗、非 JSON 或空白說明時的處理。專案測試、語法檢查及 diff check 通過，未呼叫真實 AI API。
- **我們的判斷**：接受先把任務與組員 ID 換成「任務1／組員1」再送給 AI，避免傳送原始識別代號；接受只在回應是有效 JSON 且含非空說明時顯示，否則回傳空字串，交由既有畫面提示處理，避免展示未驗證回應。
- **學到什麼**：我學到 AI 說明重排結果時，應先把任務與組員代號匿名化，並驗證回覆格式；AI 回應失敗時保留既有提示，避免把未驗證的內容顯示給使用者。

## 紀錄 #6｜2026-11-30｜試用前任務操作提示與 AI 錯誤日誌｜Copilot

- **我的提問**：
  > 我是組員 D（黃政捷）。A 做了試用前的畫面整體檢查，請在一個分支完成以下兩項修改，最後開一個 PR。
  > 開始前先執行 git status，有未 commit 的修改就停下來問我；沒有就 git checkout main、git pull，再從最新的 main 開新分支 feat-D-ui-hints。
  > 規格以 docs/spec.md 為準（3.1、15.2、15.5）。只改 ui/tasks.py、ai/client.py、tests/test_d.py、docs/ai-log/D.md，不要改 spec（A 會同步）。
  >
  > 【1. ui/tasks.py：說明怎麼手動新增、刪除任務（試用前必修）】
  > 問題：AI 失敗時畫面提示「AI 暫時無法使用，請手動新增任務」，但新增任務要點表格最下面那列，很不明顯；沒有 AI 金鑰的試用同學第一步就會卡住。
  > (a) 任務表（st.data_editor）正下方加一行 st.caption：
  >     「在表格最下面的空白列輸入任務名稱與工時即可新增；勾選列最左側的方格後，按鍵盤 Delete 或表格右上角的垃圾桶圖示即可刪除。」
  > (b) 沒有任何任務時（tasks 為空），在任務表上方加一個 st.info：
  >     「還沒有任務：按「AI 拆任務」自動產生，或直接在下方表格輸入。」
  >     有任務時不要顯示這行。
  > (c) 改完用 streamlit run app.py 實際操作，照 caption 的說明新增一列、刪除一列，確認說明和實際操作一致；如果你的 Streamlit 版本刪除方式不同（例如沒有垃圾桶圖示），就依實際畫面改寫 caption 的文字，並告訴我。
  > (d) 不要新增有 key 又傳 value= 的輸入元件；自用 key 以 tasks_ 開頭（spec 15.2、15.5）。
  >
  > 【2. ai/client.py：AI 失敗時終端機不要印整段錯誤訊息】
  > 問題：call_ai 的 except 用 logger.exception，AI 連不上時終端機會印出一整段很長的錯誤訊息，Demo 時很難看。
  > 改成 logger.warning，只記錯誤類型一行，例如：
  >     except Exception as error:
  >         logger.warning("AI 呼叫失敗：%s", type(error).__name__)
  >         return None
  > 不要把錯誤的完整內容或 API 金鑰印出來。call_ai 的回傳行為（失敗回傳 None）完全不變。
  >
  > 【3. 測試】
  > - tests/test_d.py 現有案例要全部通過；若有案例檢查 logger.exception，改成檢查 logger.warning。
  > - 新增一個案例：tasks 為空時畫面呼叫 st.info 並含「還沒有任務」，tasks 不為空時不顯示；並檢查任務表下方有含「最下面的空白列」的 st.caption。沿用檔案內 case_15_5_task_inputs_and_preferred 的 MagicMock 寫法。
  > - 執行 python run_tests.py，全部通過。
  >
  > 【4. docs/ai-log/D.md：新增紀錄 #6】
  > 格式照 spec 10.2（我的提問／使用的技巧／AI 幫了什麼／我們的判斷／學到什麼），「我的提問」貼這次的提示詞。「我們的判斷」依這次對話實際內容寫：接受、修改或否決了 AI 的哪些做法、為什麼（例如 caption 文字有沒有依實際畫面調整）。沒討論過的不要補寫，寫完先給我看，我確認後才 commit。
  >
  > 【提交】
  > commit 訊息用中文，不加任何 AI 署名（不加 Co-Authored-By 等字樣）；push 到 feat-D-ui-hints 並開 PR，PR 描述列出以上修改；等 A 審查後再合併。
- **使用的技巧**：限定修改檔案與驗收方式；以 MagicMock 覆蓋任務為空／非空的畫面提示，並啟動 Streamlit 實際操作新增與刪除。
- **AI 幫了什麼**：在空任務畫面加入提示、在表格下方加手動操作說明；將 `call_ai` 例外日誌改為只記錯誤類型並維持失敗回傳 `None`；補上畫面提示測試並更新連線失敗測試。完整測試套件通過。實際操作新增一筆測試任務，再以選取列後出現的工具列垃圾桶圖示刪除。
- **我們的判斷**：實測 Streamlit 1.67.0，選取任務列後畫面確實出現 `Delete row(s)` 垃圾桶圖示，且可用它刪除任務，因此保留指定的 caption 文字，沒有依畫面改寫；實際驗證的是垃圾桶刪除路徑，沒有另行驗證鍵盤 Delete。AI 連線失敗時僅記錄例外類型，避免完整錯誤內容或金鑰出現在終端機。
- **學到什麼**：任務表能直接編輯不代表新手容易發現操作方式；實際開啟畫面確認新增與刪除入口，才能知道提示文字是否符合使用者會看到的介面。

## 紀錄 #7｜2026-12-01｜v2.0 AI 與任務分頁改版｜Copilot

- **我的提問**：
  > 我是組員 D（黃政捷）。規格已更新為 v2.0（docs/spec.md，main 最新 commit 為 c17ec68），請一次完成我負責的全部修改，最後開一個 PR。
  >
  > 【開始前】
  > 1. 執行 git status，有未 commit 的修改就停下來問我。
  > 2. git checkout main、git pull，確認最新 commit 是 c17ec68 之後的版本，再從 main 開新分支 feat-D-v2。
  > 3. 完整讀過 docs/spec.md 的以下章節：設計原則（開頭）、3.1（分頁 1 與表格下方的共通規則）、5.1–5.6（特別是 5.3「AI 對話的共同規則」與「任務對話」、5.4「錯誤種類與訊息」、5.5「呼叫參數」與「請求大小限制」）、14、15.2、15.5、16.1 的 D 表格、17 的案例 5、8、10、11、41–43、45、46、49。函式名稱、參數順序、回傳格式一律照 16.1。
  > 4. 只修改 ai/client.py、ai/tasks.py、ai/availability.py、ai/files.py、ai/chat.py、logic/validators.py、ui/tasks.py、tests/test_d.py、docs/ai-log/D.md。ai/files.py、ai/chat.py 已由 A 放好空殼，請換成真正的程式。
  > 5. 會用到別人的函式，main 上已有空殼或新版，直接呼叫即可：
  >    - B：CATEGORIES、next_task_id、split_task(tasks, task_id, parts)、copy_task_for_all、merge_ai_tasks(existing, ai_tasks, mode)
  >    - A：update_tasks(new_tasks, undo_label=None)（已可用）、build_chat_context(project, members, tasks, capacities, today)
  >    - st.session_state["capacities"] 由 A 在畫出分頁前就算好（refresh_capacities），分頁 1 直接讀即可，不要自己算。
  >
  > 【1. ai/client.py：call_ai 與錯誤種類】
  > - call_ai(prompt, images=None, timeout=15) → (文字 或 None, 錯誤種類 或 None)。
  > - 錯誤種類照 spec 5.4 的表格：
  >   - "no_key"：.env 三個值缺任一個，不呼叫外部服務。
  >   - "quota"：429。
  >   - "timeout"：逾時。
  >   - "error"：其他錯誤。
  >   終端機只記錯誤類型一行，不印完整錯誤或金鑰。
  > - 刪除 mask_names，不再遮蔽姓名（spec 5.2：專案不做去識別化）。
  > - images 是 list，每項為 (mime 類型, bytes)，以 base64 的 image_url 放進同一則 user 訊息（OpenAI 相容格式）。
  > - reasoning_effort 最低、JSON 格式回應照舊。
  > - 新增 parse_ai_json(text)：去程式碼區塊 → json.loads → 失敗時取第一個 { 到最後一個 }（或 [ 到 ]）再試；無法解析回傳 None。ai/tasks.py 與 ai/availability.py 原本各自的 _strip_json_fence 改用它。
  > - 所有呼叫 call_ai 的函式，都依錯誤種類轉成 spec 5.4 表格的訊息：
  >   - 拆任務：用「手動新增任務」。
  >   - 可用時間解析：訊息仍要含「請手動填寫每週可用小時」。
  >   - 對話：回覆為訊息本身。
  >
  > 【2. 提示詞（spec 5.3）】
  > - 所有提示詞開頭加「請用繁體中文回答。」。
  > - build_task_prompt 與 split_tasks_with_ai 改成 16.1 的新參數（skill_counts、existing_titles、attachment_text、images、mode），提示詞照 5.3，AI 回傳要含 category。
  > - 有附件文字或圖片時，call_ai 的 timeout 傳 30。
  > - 可用時間提示詞加上「每週固定不能工作的日子不要列成日期」那兩行。
  > - 新增 estimate_hours_with_ai(description, titles)。
  > - explain_reassign_with_ai(before, after, metrics, names)：改用組員姓名說明，不再換成代號。
  >
  > 【3. 寬鬆解析（spec 5.4）】
  > - ai/tasks.py：validate_task 改名為 normalize_task(task) → (清理後的 dict 或 None, 訊息)，規則照 5.4 表格。
  > - split_tasks_with_ai 照 5.4 的整體規則：頂層可為 list、最多 15 個、重複名稱去除、「看不懂」與「沒回應」的訊息分開。
  > - logic/validators.py 的 validate_availability 照 5.4 可用時間表格：
  >   - 接受數字字串（「6小時」取 6）。
  >   - M/D、M-D 日期補上年份，補成讓日期落在專題期間內的那一年；期間跨年時，起始日與截止日的年份都要試。
  >   - 去除重複日期。
  >   - 每週超過 60 小時改為 60，並提示。
  > - parse_availability_with_ai(text, start, deadline) 拿掉 names 參數。
  >
  > 【4. ai/files.py】extract_text(filename, data)：
  > - txt：UTF-8，失敗再試 cp950。
  > - pdf：pypdf。
  > - pptx：python-pptx。
  > - 圖片：回傳空字串。
  > - 讀不到文字時回傳訊息「{檔名} 讀不到文字」。
  >
  > 【5. ai/chat.py：兩個對話函式，照 spec 5.3「AI 對話的共同規則」】
  > - 常數 MAX_CHAT_ROUNDS = 10（空殼已有）。送出時只取 history 的最後 MAX_CHAT_ROUNDS × 2 筆（紀錄裡「（組長已套用…）」這類說明也算在內，照順序取最後幾筆即可）。
  > - 提示詞依序放：
  >   1. 「請用繁體中文回答。」
  >   2. context（專題背景；呼叫端用 build_chat_context 產生，內含任務 id）
  >   3. 附件文字（只有任務對話，空字串就不放）
  >   4. 最近的對話紀錄（標示誰說的）
  >   5. 這次的訊息
  >   6. 回傳格式要求
  > - chat_about_tasks(history, context, tasks, message, attachment_text="") → (回覆, 新任務 list 或 None)，照 spec 5.3「任務對話」：
  >   - AI 回傳格式：{"reply": ..., "tasks": [{"id", "title", "est_hours", "category"}] 或 null}。
  >   - 提示詞要說明：「現有任務保留原本的 id，新任務的 id 填 null；沒列出的任務代表刪除；固定的任務必須原樣保留」。
  >   - 每項先經 normalize_task，再依 id 對應成完整的任務 dict：
  >     - id 對得到現有任務：沿用原任務的負責人、狀態、實際工時、截止日、group 等欄位，只更新 title、est_hours、category；工時有變時 est_source 改為 "ai"。
  >     - id 是 null 或對不到：當成新任務，用 next_task_id 依序產生 id，其他欄位照 5.4 的預設值（est_source "ai"、assignee null、locked false、status "todo"、actual_hours null、due_date null、group null、depends_on []）。
  >     - 現有任務沒出現在清單中：代表刪除。
  >     - 固定（locked）的任務被改動或刪除時，以原任務放回原位置。
  >   - 失敗時回覆為錯誤訊息，新任務為 None。
  > - chat_about_assignment(history, context, message, tasks, members) → (回覆, 換人建議 dict：任務 id → 組員 id)：
  >   - AI 回傳 {"reply", "changes": [{"task": 任務 id, "to": 組員姓名}]}。任務用 id 對應，因為名稱可能重複；組員用 name 對應。
  >   - 以下建議都略過：對不到的、任務已完成、組員 active 為 false、負責人沒變。
  >   - 提示詞要說明「你只能提出建議，由組長確認效果後決定是否套用；已完成的任務不要移動；任務請用 id」。
  >   - 失敗時回覆為錯誤訊息，換人建議為 {}。
  >
  > 【6. ui/tasks.py（分頁 1）照 spec 3.1 重做】
  > - 只留「專題描述」一個輸入框（刪專題類型、組員程度）；少於 15 字時提示「描述越具體，AI 拆的任務越貼近你們的專題」。
  > - st.file_uploader（多檔：png、jpg、jpeg、txt、pdf、pptx；key 以 tasks_ 開頭）：
  >   - 文字檔用 extract_text 取文字，合併後存在 st.session_state["tasks_attachment_text"]，拆任務與對話都會用到。
  >   - 合計超過 8,000 字時截斷，並提示「附件文字太長，只送出前 8,000 字」。
  >   - 圖片最多 3 張、每張最多 4 MB，超過的不送出並提示。
  >   - 檔案不存檔；讀不到文字的提示要顯示出來。
  > - 所有 AI 動作（拆任務、估工時、對話）：
  >   - 用 st.spinner("AI 處理中…") 顯示等待。
  >   - 用 st.session_state["tasks_ai_running"] 在處理完成前停用 AI 按鈕與對話輸入，成功或失敗都要清掉。
  > - 「AI 拆任務」：
  >   - 沒有任務時直接拆（mode "replace"）。
  >   - 已有任務時用 st.dialog 讓使用者選：
  >     - 「補充缺少的任務」：預設選項，mode "add"，existing_titles 為現有任務名稱。
  >     - 「全部重新拆」：先列出會被刪除的任務名稱，再按確認。
  >   - skill_counts 由 members 的 skills 統計（只算 active 的組員）。
  >   - 寫入用 update_tasks(..., undo_label="AI 拆任務")。
  > - 任務表欄位：
  >   - 任務名稱。
  >   - 工時：NumberColumn 0.5–20、間隔 0.5、可留空。
  >   - AI：唯讀窄欄，est_source 為 ai 時顯示「AI」。
  >   - 類型：SelectboxColumn，選項 [""] + CATEGORIES。
  >   - 截止日：DateColumn，限專題期間。
  >   - 固定：CheckboxColumn，對應 locked。
  >   刪掉「偏好負責人」與原本的「來源」欄。
  > - 依截止日排序顯示（沒有截止日的排最後）；寫回時用 id 對應，不可因排序而改錯列。
  > - 有任務的截止日不在專題期間內時（例如專題日期改過），保留原日期，並在表格上方提示「○○的截止日不在專題期間內」。
  > - 名稱空白的列不寫入並提示，但其他列的修改照常寫入（spec 15.5）；工時留空可以存檔（est_hours 為 null）。
  > - 刪除的列裡有已完成的任務時，先不套用，顯示「○○已完成，確定要刪除嗎？」並提供「確定刪除」按鈕。
  > - 有工時為 null 的任務時，顯示「AI 估計工時」按鈕：呼叫 estimate_hours_with_ai，只補 null 的工時，est_source 設為 "ai"，undo_label="AI 估計工時"。
  > - 選任務後的協作區（選單與按鈕放同一行）：
  >   - 「拆給幾人」：number_input 2–6，呼叫 split_task。
  >   - 「全員參與」：呼叫 copy_task_for_all，member_ids 為 active 組員，依名單順序。
  >   - 無法拆分時提示原因。
  > - AI 對話（expander「請 AI 修改任務」），規則照 spec 5.3：
  >   - 紀錄存在 st.session_state["tasks_chat_history"]，畫面顯示完整紀錄，不存檔。
  >   - 送出時：
  >     context = build_chat_context(project, members, tasks, st.session_state["capacities"], date.today().isoformat())
  >     呼叫 chat_about_tasks(history, context, tasks, message, st.session_state.get("tasks_attachment_text", ""))。
  >   - AI 回傳新任務時，把完整清單存在 tasks_pending_tasks，並用 id 比對現有任務、列出差異：
  >     - 新增：列出名稱與工時。
  >     - 刪除：列出名稱；其中已完成的任務要標「（已完成）」。
  >     - 修改：列出名稱與工時的前後變化。
  >   - 「套用」：直接用 tasks_pending_tasks 呼叫 update_tasks(..., undo_label="AI 修改任務")，並在紀錄加 {"role": "user", "content": "（組長已套用這次的修改）"}。
  >   - 「不要」：丟棄，並在紀錄加「（組長沒有套用這次的修改）」。
  >   - 「清除對話」：清空紀錄與 tasks_pending_tasks。
  >   - 按鈕用 on_click 回呼。
  > - 其他：
  >   - ai_enabled 為 false 時，所有 AI 按鈕與對話停用。
  >   - 有 key 的輸入元件不傳 value=。
  >   - 自用 key 以 tasks_ 開頭。
  >   - 表格下方的新增刪除說明保留。
  >
  > 【7. tests/test_d.py】
  > - 刪除案例 16（姓名遮蔽），以及所有 mask_names、names 參數相關的檢查。
  > - 假的 call_ai 改成回傳 (文字, 錯誤種類) 的格式。
  > - 依 spec 17 改寫或新增：
  >   - 案例 5：call_ai 回傳 (None, "error") 時，訊息為「AI 沒有回應，請手動新增任務或稍後再試」。
  >   - 案例 8：訊息改為「AI 回應有 1 個任務看不懂，已略過」。
  >   - 案例 10、11、41、42、43。
  >   - 案例 42 另外加一個跨年檢查：期間 2026-12-20 至 2027-01-10，「1/5」補成 2027-01-05。
  >   - 案例 45：換人建議用任務 id。
  >   - 案例 46：對話紀錄用「第 n 題」，不要用「問題 n」，因為「問題 1」也出現在「問題 10」裡。要檢查：
  >     - 提示詞只含第 3–12 題。
  >     - T1 原樣放回。
  >     - T2 仍指派給 m1、工時改為 5。
  >     - 「做海報」的 id 為 T3。
  >   - 案例 49。
  > - 分頁 1 用 MagicMock 加兩個檢查：「名稱空白的列不擋其他列寫入」、「工時留空可寫入」。
  > - 預期值照 spec 17，不可為了通過而改；若你認為 spec 算錯，停下來告訴我。
  > - 執行 python run_tests.py，test_d 必須全過；其他人的測試因介面改變而失敗時，列出是哪幾個，不要改別人的檔案。
  >
  > 【8. 畫面確認】執行 streamlit run app.py（有 .env 就實際呼叫 Gemini），依序做：
  > 1. 上傳一個 txt 與一張圖片後 AI 拆任務。
  > 2. 已有任務時選「補充缺少的任務」，確認手動任務沒有被刪。
  > 3. 留一個工時空白，再按「AI 估計工時」。
  > 4. 先把一個任務指派給某人（可在分頁 3 按分配），再用對話請 AI 修改一次並套用。確認：
  >    - 該任務的負責人沒有被清掉。
  >    - 接著追問一句時，AI 知道剛剛已套用。
  > 5. 「拆給 3 人」與「全員參與」各一次。
  > 6. 處理中連按按鈕，確認不會送出兩次。
  > 7. 把 .env 的金鑰暫時拿掉，確認出現「還沒設定 AI 金鑰」的訊息；測完改回來。
  > 記下 Gemini 的實際回應有沒有遇到要靠寬鬆解析才處理得了的格式、有沒有照要求保留任務 id，以及有沒有遇到 429。截圖存在自己電腦即可，不要 commit。
  >
  > 【9. docs/ai-log/D.md】由你直接根據這次對話紀錄與程式撰寫，不用先問我。新增紀錄 #7（v2.0 改版）：
  > - 「我的提問」：貼這份提示詞。
  > - 「我們的判斷」：寫接受或修改了 AI 的哪些做法與原因，例如：
  >   - 寬鬆解析的範圍。
  >   - 補充模式為什麼是預設。
  >   - 固定任務怎麼保護。
  >   - 任務對話為什麼用 id 對應（否則套用後負責人與狀態會遺失）。
  >   - 為什麼只送最近 10 輪。
  >   - 換人建議為什麼用任務 id。
  >   - 錯誤訊息為什麼要分種類。
  >   - 實測 Gemini 時遇到什麼。
  >   沒有討論過的不要補寫。
  > - 「學到什麼」：寫這次新學到的。
  >
  > 【提交】
  > commit 訊息用中文，不加任何 AI 署名；push 到 feat-D-v2 並開 PR，PR 描述列出以上修改、測試結果與 Gemini 實測觀察；等 A 審查後再合併。
- **使用的技巧**：先依規格與既有函式介面實作，再以 mock 回應覆蓋 AI 成功、格式錯誤與連線錯誤；用跨年日期、固定任務及有負責人的既有任務驗證資料保留；以完整測試套件確認跨組既有測試未被破壞。
- **AI 幫了什麼**：完成 AI client、任務與可用時間解析、附件擷取、對話處理、分頁 1 與 D 的 v2 驗收測試。`python run_tests.py` 全部通過，Python 語法檢查與 `git diff --check` 通過。實際啟動 Streamlit 並確認任務表、操作說明與 demo 畫面可載入。以合成 txt 與 PNG 直接呼叫 Gemini 任務拆解，收到 12 個可解析任務且沒有格式略過訊息；再以合成任務對話驗證 T1、T2 的 id 保留、新任務取得 T3；沒有遇到 429。另一次 Gemini 工時估計逾時，回傳手動填寫提示。由於瀏覽器上傳控制未能開啟檔案選擇器，沒有完成指定的完整 UI 互動流程；Gemini 測試是在本機直接呼叫程式函式，不是從畫面上傳。
- **我們的判斷**：照規格採用任務 id 保留既有任務欄位，避免套用 AI 清單時負責人、狀態等資料遺失；固定任務以原資料放回清單，避免 AI 意外改動；歷史只送最近十輪，符合共同規則並限制請求內容；錯誤依種類轉換訊息，讓使用者知道是缺金鑰、額度、逾時或其他失敗。Gemini 合成資料拆解和對話遵守了回傳格式與 id 對應，但工時估計曾逾時；UI 上傳流程未完成，所以不把程式函式呼叫當成畫面驗收。
- **學到什麼**：測試 AI 流程時，假回應也要符合實際協定的外層結構（任務對話的 `reply` 與 `tasks`），否則測到的是 fixture 格式錯誤，不是清單合併行為。寬鬆解析與資料保留規則需要分開驗證，才能定位錯誤來源。

## 紀錄 #8｜2026-12-01｜A 檢查後的修正｜Copilot

- **我的提問**：
  > 我是組員 D（黃政捷）。A 已經初步檢查過 feat-D-v2：AI 邏輯全部正確（A 照 spec 17 獨立驗算 31 項都通過），和最新的 main 合併也沒有衝突。請在同一個分支完成以下修正，然後開 PR。
  >
  > 【開始前】
  > 1. 執行 git status，有未 commit 的修改就停下來問我。
  > 2. git checkout feat-D-v2，再執行 git fetch origin、git merge origin/main，把 B 和 A 已合併的內容併進來（A 試過，不會衝突）。合併後執行 python run_tests.py，四個測試檔都要通過。
  > 3. 只修改 ui/tasks.py、ai/tasks.py、ai/chat.py、tests/test_d.py、docs/ai-log/D.md。
  >
  > 【1. 分頁 1 的表格不會即時更新（必修）】
  > A 在瀏覽器實測：選一個任務按「拆給幾人」，資料已經拆好並存檔，但上方表格仍顯示舊的列，要再點別的地方才更新。原因是寫入發生在表格畫完之後，同一次執行沒有重畫。
  > - 「拆給幾人」「全員參與」「AI 估計工時」「AI 拆任務」，以及任何在表格畫完後才呼叫 update_tasks 的地方，都要改成以下其中一種：
  >   - 寫入後呼叫 st.rerun()；或
  >   - 改成按鈕的 on_click 回呼（spec 15.5）。
  > - 改完在瀏覽器實際按一次「拆給幾人」和「全員參與」，確認表格立刻出現新的列。
  >
  > 【2. 固定的任務也要能拆（照 spec）】
  > 目前「拆給幾人」會擋掉固定的任務，但 spec 4.6 與案例 19 允許拆分固定的任務：第 1 份沿用原任務的負責人與固定，其他各份未指派、未固定。請拿掉對 locked 的阻擋；待估與已完成的任務仍然不能拆。
  >
  > 【3. 截止日空白時顯示「None」】
  > 任務表的截止日欄，沒有截止日時要顯示空白，不要顯示「None」。
  >
  > 【4. 「補充缺少的任務」提示詞重複】
  > build_task_prompt 在 mode 為 "add" 時，「請只補上還缺少的任務（最多 10 個），不要重複已有的任務」出現了兩次。照 spec 5.3：只把「請把專題拆成 5 到 15 個任務」換成「目前已有下列任務：…。請只補上還缺少的任務（最多 10 個），不要重複已有的任務」，只出現一次。
  >
  > 【5.（建議）AI 對話不要重複送資料】
  > chat_about_tasks 與 chat_about_assignment 除了 context（build_chat_context 產生的專題背景，裡面已經有每個任務的 id、名稱、工時、負責人、狀態，以及每位組員的資料），又另外附上整份任務與組員的 JSON，內容重複，會多用免費額度。建議拿掉另外附的 JSON，只靠 context。拿掉後請用 Gemini 實測一次，確認 AI 仍然會照規定回傳任務 id；若實測發現拿掉後 AI 回不出 id，就保留，並在 ai-log 寫明原因。
  >
  > 【6. 補完畫面確認】
  > 上次 ai-log 寫到上傳檔案的畫面流程沒有完成。請執行 streamlit run app.py，補做以下幾項：
  > 1. 上傳一個 txt 與一張圖片後按「AI 拆任務」。
  > 2. 已有任務時選「補充缺少的任務」，確認原本的任務沒被刪。
  > 3. 用「請 AI 修改任務」改一次並套用，再追問一句，確認 AI 知道剛剛已套用。
  > 4. 處理中連按按鈕，確認不會送出兩次。
  > 5. 把 .env 的金鑰暫時拿掉，確認出現「還沒設定 AI 金鑰」；測完改回來。
  > 截圖存在自己電腦即可，不要 commit。
  >
  > 【7. 測試】
  > - tests/test_d.py 加一個檢查：固定的任務呼叫 split_task 後，第 1 份仍固定、第 2 份未固定（呼叫 B 的 split_task，驗證分頁 1 不再擋掉）；若這個檢查不容易寫在 test_d，就在 ai-log 寫明用畫面實測確認。
  > - 執行 python run_tests.py，四個測試檔都要通過；其他人的測試若失敗，列出是哪幾個，不要改別人的檔案。
  >
  > 【8. docs/ai-log/D.md】由你直接根據這次對話紀錄與程式撰寫，不用先問我。新增紀錄 #8（A 檢查後的修正）：
  > - 「我的提問」：貼這份提示詞。
  > - 「我們的判斷」：寫接受或修改了哪些做法與原因，例如表格為什麼沒有即時更新、選擇 st.rerun 或 on_click 的理由、為什麼固定的任務要能拆、第 5 項有沒有採用與實測結果。沒有討論過的不要捏造。
  > - 「學到什麼」：寫這次新學到的，不要沿用前幾筆。
  >
  > 【提交】
  > commit 訊息用中文，不加任何 AI 署名（不加 Co-Authored-By 等字樣）；push 到 feat-D-v2 並開 PR（base 為 main），PR 描述列出 v2.0 的全部修改、這次的修正、測試結果與 Gemini 實測觀察；等 A 審查後再合併。
- **使用的技巧**：沿用 A 合併後的分頁與 B 的 `split_task`，用 MagicMock 點擊分頁按鈕並檢查更新後清單；以 context-only 的合成任務資料呼叫 Gemini，直接驗證回傳 id；完整執行四個測試檔。
- **AI 幫了什麼**：在任務清單寫入後觸發 `st.rerun()`，包括 AI 拆任務、AI 估時、表格編輯、拆分與全員參與；允許固定任務進入 `split_task` 並測試第一份保持固定、後續份未固定；將空截止日轉成日期型別的空值；修正 add 模式提示詞重複，並移除兩種 AI 對話中重複附送的任務／組員 JSON。`python run_tests.py` 四個測試檔全數通過。Gemini context-only 實測回傳 T1、T2，保留固定 T1 並依 T2 id 更新任務；這次呼叫成功，未遇到 429。瀏覽器上傳合成 TXT 與 PNG 後執行補充拆任務，原有 T1–T4 保留並新增任務；拆給 3 人及全員參與後，表格列數立即更新。任務對話第一次逾時，重試成功將 T2 工時從 4 改為 5，負責人 m2 與 todo 狀態保留；追問能辨識已套用的修改。未觀察到 429，也未看到格式略過訊息，因此不能判定本次是否用到寬鬆解析。隔離的無金鑰瀏覽器頁面顯示「還沒設定 AI 金鑰，請見 README 的「AI 設定」，或改用手動輸入」；該測試透過停用 dotenv 並移除測試程序的 AI 環境變數完成，沒有修改 `.env`。
- **我們的判斷**：採用 `st.rerun()`，因為拆分、全員參與、估時與表格寫入都在表格畫出後才執行，寫入後立即重跑能讓同一次互動的畫面重新讀取最新任務；AI 拆任務也明確重跑，避免畫面狀態依賴繼續執行到表格。移除 locked 阻擋是依 spec 4.6／案例 19；第一份仍由 B 的 `split_task` 保留原負責人與固定狀態。第 5 項採用，因 `build_chat_context` 已包含任務 id 與組員資訊；Gemini 只收到背景仍成功回傳 T1、T2 id，因此不再重複送 JSON。空截止日用 pandas 日期空值交給 `DateColumn`，避免把 Python `None` 當文字顯示。瀏覽器實測確認附件補充不刪除既有任務、操作後表格即時更新，且 AI 套用工時修改後保留原負責人與狀態；缺金鑰訊息也已在隔離瀏覽器畫面確認。處理中快速連按是否會重複送出尚未實測，不把它記為已驗收。
- **學到什麼**：Streamlit 腳本由上往下執行時，表格之後的狀態寫入不會回頭更新已輸出的元件；必須讓互動觸發新一輪腳本執行。另學到把結構化任務 JSON 重複附在已含相同資料的背景後，會徒增請求內容，而不一定能改善模型依 id 作答。
