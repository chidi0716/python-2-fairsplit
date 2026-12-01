# 開發規格：公平分工引擎（FairSplit）

| 項目 | 內容 |
|---|---|
| 課程 | 程式設計-Python（國立中央大學，黃鈺晴老師） |
| 組別 | 4 人：A 林其棣、B 董謙耀、C 鄭勤翰、D 黃政捷 |
| 版本 | v2.0（2026-11-30） |
| 主題依據 | Microsoft × NCU AI Innovation Demo Day 競賽辦法（主題：AI for Better Campus & Life）；本專題為課堂期末專題，不參賽 |
| 一句話目標 | 讓大學小組看到「誰的負擔超過他的可用時間」，並取得分工建議 |

**摘要**

- **問題**：小組分工靠感覺，工時估不準、每人可用時間不同，常到截止前才發現有人負擔過重。
- **做法**：AI 把專題描述（可附上課程公告、截圖等檔案）拆成任務並估工時，把「週三晚上有空」這類句子轉成可用時間；Python 依負載率（分配工時 ÷ 可用工時）用貪心法分配，負載率差距 0.1 以內時優先給擅長該類任務的組員，並計算公平指標與完成率；專題進行中依實際工時做最少變動的重排；最後由組長決定是否採用。
- **使用者**：組長（或負責分工的那一位）一人操作。
- **三大功能**：任務拆解與編輯、可用時間與自動分配、公平指標與進度（第 3 節）。

**設計原則**（所有畫面都要對照）

1. 一個畫面一個主要動作；其他收進次要按鈕或「進階」區。
2. 不填也有合理結果（好的預設值）。
3. AI 只提議、人決定：AI 的修改先顯示差異，按「套用」才寫入；「固定」的任務 AI 不能碰。
4. 不默默改掉使用者的東西：會刪除或覆蓋前，先列出會改哪些。
5. 出問題時告訴人下一步，不只說「有問題」。
6. 不排名，也不標「最忙」「最閒」（訪談結論）。

---

## 1. 問題與需求

### 1.1 問題陳述

大學小組報告與專題的組員（社團、系學會等校園團隊也一樣），在分配任務時因為工時估不準、每人可用時間不同、進度不透明，常到截止前才發現負擔不均或進度落後。

本組 4 位組員在過去的小組作業中都遇過上述三種狀況。

**實例**：某組的小報告每人分到數量相近的主題，但有的主題要蒐集資料、查證與計算，有的只要整理基本概念，實際工作量差很多。只看主題數無法判斷是否公平，因此本工具以工時而非任務數衡量負載（1.4、4.1）。

### 1.2 目標使用者

| 項目 | 設定 |
|---|---|
| 主要使用者 | 大學課堂報告與專題小組的組長（或負責分工的那一位），一人操作 |
| 使用時機 | 分工會議當下；專題進行中回來更新進度、有人請假或進度落後時 |
| 主要設計與測試情境 | 3–5 人、10–20 個任務、專題期間 2–8 週；人數與任務數沒有程式上限 |
| 延伸情境 | 社團活動、系學會等需要分工的校園團隊 |

### 1.3 訪談規劃

**對象與方式**：每位組員訪談 2 位非本組同學，共 8 位，每人約 3 分鐘，傳訊息或當面皆可，只記原話。
**告知與去識別化**：訪談開始前先說明「回答會去掉姓名後用在課堂專題與簡報」，對方同意才記錄。紀錄存 `docs/interviews.md`，只寫「受訪者 1／系級」，不寫姓名、學號與聯絡方式。

| # | 問題 | 要驗證的假設 |
|---|---|---|
| Q1 | 你上次做小組報告時，任務怎麼分的？事後有沒有覺得誰特別重或特別輕？是怎麼發現的？ | 負擔不均是常見問題，且多半很晚才發現 |
| Q2 | 如果分工前要填「每週有空幾小時」，你願意嗎？什麼情況下你會不想填？ | 可用工時這個輸入是否可行 |
| Q3 | 如果畫面顯示「你的負載率比其他人高」，你覺得有用還是有壓力？希望怎麼呈現？ | 公平指標會不會被當成監控 |
| Q4 | 你有沒有直接請 ChatGPT 或 Copilot 幫忙分工過？結果有用嗎？ | 聊天機器人能不能取代本工具 |

### 1.4 設計決定

| 問題 | 決定 | 依據 |
|---|---|---|
| 「公平」怎麼定義 | 負載以工時計算，不以任務數計算（1.1 實例）；負載率越接近彼此越公平（4.1）；難度由工時反映；專題進行中以整個專題的總負擔計算（4.7） | Q1、Q3 回饋 |
| 可用工時怎麼取得 | 只收「每週可用小時」、請假日期與擅長項目，不收原因或備註；可用一句話描述（AI 轉成數字，原句不存檔），或直接填；沒填的人視為和大家一樣（4.2） | Q2：只願意填大概的數字 |
| 誰適合做什麼 | 每人勾選擅長項目；任務標類型；分配時在差距 0.1 以內優先給擅長的人（4.3） | 組長回饋：每人擅長不同，「初學者」這類分級太粗 |
| 被當成監控 | 只呈現負載率與工時，不做排名、排序，也不加「最忙」「最閒」等標籤（4.4）；群組摘要預設只列「誰做什麼」（3.1） | Q3：「千萬不要做成排行榜」 |

---

## 2. 解決方案總覽

### 2.1 使用流程

```mermaid
flowchart LR
    N[首次開啟<br>資料使用告知] --> G[使用教學引導<br>專題期間、貼上全組姓名]
    G --> A[專題描述<br>可附檔案]
    A --> B{AI 拆任務}
    B -- 成功 --> C[檢查並修改任務<br>工時可留空讓 AI 估]
    B -- 失敗 --> D[手動新增任務]
    D --> C
    C --> E[每人每週小時與擅長項目<br>留空＝和大家一樣]
    E --> F[按「分配」<br>Python 貪心法]
    F --> H[查看負載率、佔比<br>依人查看]
    H --> I{組長同意？}
    I -- 否 --> J[手動改負責人並固定<br>或復原]
    J --> H
    I -- 是 --> K[複製摘要貼到群組]
    K --> L[專題進行中回來<br>更新狀態與實際工時]
    L --> M[追進度：最少變動重排]
```

### 2.2 與現有做法比較

| 做法 | 記錄誰做什麼 | 估工時 | 考慮每人可用時間 | 公平指標 | 同樣輸入得到同樣結果 | 可固定部分任務再重分 |
|---|---|---|---|---|---|---|
| 共用文件／LINE 記事本 | ✓ | ✗ | ✗ | ✗ | — | ✗ |
| Trello／Notion 看板 | ✓ | 手動 | ✗ | ✗ | — | ✗ |
| 直接問 ChatGPT／Copilot | 對話內 | ✓ | 要自己描述 | 由模型生成，沒有程式驗證 | ✗ 每次答案可能不同 | 要重貼全部資料再問 |
| 公平分工引擎 | ✓ | AI 估計＋可修改 | ✓ | Python 計算，可手算 | ✓ | ✓ |

### 2.3 優勢與缺陷

| 優勢 | 缺陷 |
|---|---|
| 指標由程式算，同樣資料永遠得到同樣結果，可手算驗證 | 工時仍是估計，AI 估完要人修正 |
| 同時考慮任務工時、每人可用時間與擅長項目 | 可用時間只能設每週固定時數，忙閒變化只能用請假日期處理 |
| 不排名，只看負載是否均衡與完成率 | 單機、只有組長一人操作，沒有多人同步 |
| AI 失敗時手動輸入仍可完成全部流程 | 比直接問聊天機器人多幾個輸入步驟 |
| 專題進行中依實際工時重排，只動最少的任務 | 組員姓名與上傳的檔案會原樣送給 AI 服務（5.2） |

---

## 3. 功能表

| # | 功能 | 使用者做什麼 | 程式要做什麼 | 驗收案例 |
|---|---|---|---|---|
| 1 | 任務拆解與編輯 | 輸入專題描述、可上傳檔案，按「AI 拆任務」（已有任務時可選「補充缺少的任務」或「全部重新拆」）；逐項修改名稱、工時、類型、截止日；工時可留空再按「AI 估計工時」；拆給多人或設為全員參與；也可對 AI 說話要求修改 | 帶入專題背景與檔案呼叫 AI（5.3）→ 寬鬆解析與驗證（5.4）→ 修改先顯示差異 → 寫入 `tasks` | 5、6、8、15、19、29–31、41、43、46、49 |
| 2 | 可用時間與自動分配 | 每人填每週小時（可留空）與擅長項目，進階可填請假區間、一句話描述、不參與；按「分配」；可手動改負責人並固定、可復原 | 補齊有效時數（4.2）→ 計算可用工時 → 貪心法分配（4.3）→ 寫回 `assignee` | 1–4、7、9、10、11、14、18、20、21、24–28、42、44 |
| 3 | 公平指標與進度 | 看白話總結、長條圖、算式、佔比、依人查看；複製摘要；專題進行中更新狀態與實際工時、看重排建議 | 計算 4.4 的指標、4.5 的完成率、4.7 的總負擔與重排；AI 換人建議先顯示效果再套用 | 1–4、17、22、23、32–38、40、45、47 |

**跨功能需求**

- **資料使用告知**：第一次開啟時說明資料怎麼存、哪些內容會送給 AI（5.6）。驗收案例 12。
- **使用教學**：第一次使用時引導設定專題，側欄可隨時重開（3.1）。
- **自動存檔**：每次修改後自動寫回 `data/`，重新整理頁面不會遺失資料；只在資料有變動時寫入（15.2）。驗收案例 13。
- **資料備份**：任何時候都能下載備份檔，之後可還原（3.1）。驗收案例 38。
- **讀檔相容**：舊版或少欄位的資料檔，讀入時自動補齊（14）。驗收案例 39。

### 3.1 畫面配置

用 `st.sidebar` 加三個 `st.tabs` 分頁，依操作順序由左到右。

| 區域 | 元件 | 內容 | 負責 |
|---|---|---|---|
| 使用教學 | `st.dialog` 或主畫面卡片 | 沒有組員時自動出現；`settings.tutorial_seen` 為 true 後不再自動出現，側欄「使用教學」按鈕可重開。三步驟：① 專題名稱與起訖日 ② 一次貼上全組姓名（逗號、頓號或換行分隔，重複與空白略過）③ 三個分頁的用法 | A |
| 主畫面頂端 | `markdown`、`tabs` | 會變的使用狀態：「① 任務 ✅ 12 個 → ② 可用時間 ⚠️ 3/4 人已填 → ③ 分配 ⬜ 尚未分配」；專題進行中顯示「專題進行中：第 2 週／共 4 週」（週次算法見 4.7） | A |
| 側欄 | `text_input`、`date_input`、按鈕、`expander` | 頂端「專題期間 11/30–12/27（第 1 週／共 4 週）」；專題名稱、起始日、截止日；組員名單（新增時可一次貼上多人；每人的「編輯」可改名、刪除，按下前先寫出會改哪些；做過任務的人改為「不再參與」，可再「恢復參與」；專題開始後新增的組員問「從哪天開始參與」，預設今天）；「資料備份」區（下載備份、還原備份）；「新專題」（先提示下載備份，確認後清空並打開使用教學）；「試用範例」區（兩個按鈕：「剛開始分工」與「專題進行中（第 2 週）」，載入 `data/demo/` 並把日期平移成起始日為今天或 7 天前；後者先用貪心法分配好並把一個任務設為進行中；會覆蓋目前資料）；「使用教學」「資料使用說明」按鈕 | A |
| 分頁 1「任務」 | `text_area`、`file_uploader`、按鈕、`data_editor`、`chat_input` | 專題描述（少於 15 字時提示「描述越具體，AI 拆的任務越貼近你們的專題」）；上傳檔案（png、jpg、txt、pdf、pptx，可多個，只在這次使用中，不存檔）；「AI 拆任務」（沒有任務時直接拆；已有任務時選「補充缺少的任務」（預設）或「全部重新拆」，後者先列出會刪除的任務再確認）；任務表（任務名稱、工時、類型、截止日、固定；工時留空顯示「待估」，AI 估的工時旁標「AI」；截止日晚於專題截止日或早於起始日時保留原日期，並在表格上方提示「○○的截止日不在專題期間內」；表格下方說明怎麼新增與刪除；依截止日排序）；有待估任務時顯示「AI 估計工時」；「拆給幾人」與「全員參與」（選任務後執行，4.6）；刪除已完成任務時先提醒；AI 對話（輸入要求，AI 提出修改，顯示差異，按「套用」才寫入；可接續對話、有「清除對話」，規則見 5.3「AI 對話的共同規則」） | D |
| 分頁 2「可用時間」 | 每位組員一張卡片：`number_input`、`multiselect`、`expander` | 頂端總覽：「任務共 56 小時（另有 2 個待估）；大家可用 48 小時，還差 8 小時；平均每人每週約需 7 小時」（任務工時含未指派、不含待估；可用工時為 `capacities` 總和；「平均每人每週約需」= 任務工時 ÷ 參與人數 n ÷ 專題天數 × 7，四捨五入到小數 1 位；可用工時足夠時把「還差 X 小時」換成「時間足夠」；沒有待估任務時不寫括號；有人用估計時數時加「（時數是估計值）」）；每張卡片：每週可用小時（可留空，留空時顯示「以 X 小時估算」）、擅長項目（多選）、可用工時；修改即存檔，不需按確認；超過 40 小時時提醒「確定嗎？」；「進階」收合：請假日期區間（可新增多段）、一句話 AI 解析（結果用藍色提示，按「套用」才寫入；失敗或略過用黃色）、這段期間不參與（按下後先列出他負責的未完成任務，確認後把 `active` 設為 false，這些任務改為未指派並取消固定，與 `remove_member` 相同；之後可按「恢復參與」） | A |
| 分頁 3 上半「分配」 | 按鈕、`data_editor`、`radio` | 主按鈕：沒有任何任務指派過時為「分配」，之後為「分配未指派的任務」；次要按鈕「全部重新分配」（先確認）；「復原上一步」（分配、全部重新分配、採用重排、AI 套用之後出現，按鈕寫出要復原的動作，例如「復原：分配」；之後只要有其他修改就消失，見 15.2 `undo`）；任務或可用時間在上次分配後有變動時提示「資料有變動，建議重新分配」；切換「依任務／依組員」：依任務是指派表（負責人、固定、狀態、實際工時、截止日唯讀），依組員是每人一區塊（任務清單、合計工時、任務數）；有未完成任務的負責人可用工時為 0 時警告「○○沒有可用時間，請改派」（手動指派或之後改成不參與都會出現）；有待估任務時提示「還有 N 個任務沒有工時，不會被分配」；「分工結果（純文字）」：勾選要包含的項目，`st.code` 一鍵複製並可下載 .txt | A |
| 分頁 3 下半「公平指標」 | `altair_chart`、`metric`、`warning`、`expander` | 最上方一句白話總結（`summarize_fairness`；有任何組員的時數是用估計值補的（4.2 第 3、4 點）時，在總結後加「（時數是估計值）」，超載提示也加同一句）；一句說明「負載率＝分到的工時 ÷ 有空的工時；超過 1 代表做不完」；負載率長條圖（依組員名單順序、y 軸至少到 1、在 1 畫上限虛線、可用工時 0 的人保留位置並標「未參與」）；每人負載率與算式；每人「工作量佔比 vs 時間佔比」；全組完成率；超載提示；有人分到 0 個任務時提示「○○目前沒有分到任務」；問題附下一步（全組時間不夠：「還差 X 小時：延後截止日、刪減任務或請大家增加時間」；單一任務超過任何人的可用工時：「建議拆給多人」）；「詳細數據」收合（最大最小比、標準差、Gini、每人可用工時、分配工時、任務數、完成率、實際工時偏差）；AI 分工意見對話（可提出換人建議：先顯示「套用後」的白話總結與每人負載率前後比較，按「套用」才寫入，可復原；按「不要」就丟棄；可接續對話、有「清除對話」，規則見 5.3「AI 對話的共同規則」） | C |
| 分頁 3「追進度」 | `expander`、按鈕 | 不是「專題進行中」（4.7）時不顯示；專題進行中時移到分頁 3 最上方。內容：提示先更新狀態與實際工時；落後判定；每人「總負擔」與「剩下的時間夠不夠」；低估提醒（4.7）；最少變動重排建議（列出要移動的任務）、前後比較、「採用」、「AI 說明原因」；無法改善時說明原因與下一步 | A |

AI 按鈕在 `ai_enabled` 為 `false` 時停用（`disabled=True`）。呼叫 AI 期間用 `st.spinner("AI 處理中…")` 顯示等待，並以該分頁自己的 key（例如 `tasks_ai_running`）在處理完成前停用同一組按鈕，避免連按送出兩次請求。

擅長項目與任務類型共用一份清單（`CATEGORIES`，定義在 `logic/task_ops.py`）：資料蒐集、文書撰寫、簡報製作、上台報告、程式開發、美編設計、統整協調。

所有存檔類動作完成時用 `st.toast` 回饋（例如「已儲存小明的可用時間」）。

---

## 4. 公平定義與分配規則

### 4.1 名詞

| 符號 | 名稱 | 定義 |
|---|---|---|
| H_i | 有效每週時數 | 組員 i 用於計算的每週小時，補齊規則見 4.2 |
| C_i | 可用工時 | 組員 i 在專題期間可投入的總小時，算法見 4.2 |
| W_i | 分配工時 | 指派給組員 i 的所有任務 `est_hours` 總和；未指派或工時為 null 的任務不計入任何人 |
| L_i | 負載率 | W_i ÷ C_i；C_i = 0 的組員不計算；C_i > 0 但沒分到任務的組員 L_i = 0 |
| n | 參與人數 | C_i > 0 的組員人數 |

任務難度不另設欄位，由估計工時反映。

C_i = 0 的組員（不再參與、全部請假）即使有固定或已完成的任務，也不計入負載率與公平指標，畫面標「未參與」。

### 4.2 可用工時計算

**有效每週時數**（`effective_hours`）：

1. `active` 為 false 的組員：0。
2. `weekly_hours` 有填數字：用該數字。
3. `weekly_hours` 為 null：用其他 `active` 且有填數字者的平均。
4. 全部 `active` 組員都沒填：每人用預設值 6 小時（`logic/capacity.py` 的常數 `DEFAULT_WEEKLY_HOURS`），畫面標「估計」。

**可用工時**：

```text
計算起點 = 起始日與組員加入日（joined）兩者較晚者
可用天數 = 計算起點到截止日（兩端都算）的天數 − 落在這段期間內的請假日期數
C_i     = H_i ÷ 7 × 可用天數
```

- 畫面計算 `capacities` 時，先用 `effective_hours` 補好每人的 H_i，再把補好時數的組員 dict 傳給 `calc_capacity`。
- 請假日期若重複或落在期間外，不扣除。
- 顯示時四捨五入到小數 1 位，計算時保留原值。
- 範例：`start` 2026-11-23、`deadline` 2026-12-18 共 26 天；組員每週 8 小時、1 個請假日 → 8 ÷ 7 × 25 ≈ 28.6 小時。

### 4.3 分配規則（貪心法）

1. 排除 C_i = 0 的組員；若沒有任何人可分配，顯示「請先輸入可用時間」並停止（`assign_tasks` 回傳空 dict，畫面不改動任何指派）。
2. 以下任務維持原負責人，先計入該組員的 W_i，不參與後續分配：`locked` 為 true；`status` 為 `"done"`；`only_unassigned` 為 true 時已有負責人的任務。沒有負責人的已完成任務不計入任何人。`est_hours` 為 null（待估）的任務不分配、不計入。
3. 其餘任務依 `est_hours` 由大到小排序；工時相同時依 `id` 的數字部分由小到大排序（T2 排在 T10 前面，結果才會固定）。
4. 依序處理每個任務：對每位組員計算「接下這個任務後的新負載率」，找出新負載率最低的人。並列時依序比較：可用工時較大者優先 → 組員 `id` 的數字部分較小者優先。
5. 若任務有類型（`category`），在擅長該類型的組員中，用第 4 步同樣的方式找出新負載率最低者；他的新負載率不超過第 4 步最低值加 0.1 時，改分給他；否則分給第 4 步找到的人。0.1 定義為 `logic/planner.py` 的常數 `SKILL_TOLERANCE`。

`assign_tasks` 回傳 dict（任務 id → 組員 id），含第 2 步維持原負責人的任務；沒有負責人的已完成任務與待估任務不在 dict 內。`ui/assign.py` 只把結果寫回未固定、未完成的任務；`only_unassigned` 時只寫回原本沒有負責人的任務。

**為什麼用貪心法**：先放大任務、再用小任務補空隙，每一步都能手算。

### 4.4 公平指標

| 指標 | 公式 | 解讀 | 邊界情況 |
|---|---|---|---|
| 最大最小比 | max(L) ÷ min(L) | 1.0 代表完全一樣；越大越不均 | min(L) = 0 時顯示「—」，函式回傳 `None` |
| 標準差 | 母體標準差 √(Σ(L_i − 平均)² ÷ n) | 0 代表完全一樣 | n = 1 時為 0 |
| Gini 係數 | Σ_i Σ_j \|L_i − L_j\| ÷ (2 × n² × 平均) | 0 代表完全均衡，最大接近 1 | 平均為 0 時回傳 0 |
| 超載 | L_i > 1 | 分到的工時超過他的可用時間 | 標「超過可用時間」，不自動處理 |
| 工作量佔比 | W_i ÷ ΣW | 這個人分到全組工作的幾成 | ΣW = 0 時回傳空 dict |
| 時間佔比 | C_i ÷ ΣC（只計 C_i > 0） | 這個人提供全組時間的幾成 | ΣC = 0 時回傳空 dict |

**白話總結**（`summarize_fairness`）：

| 情況 | 文字 |
|---|---|
| 沒有負載率 | 「還沒有分配結果」 |
| 有人超載 | 「{姓名}的工作超過可用時間」，多人用頓號連接，依組員名單順序 |
| 沒有超載，且最高與最低負載率相差 ≤ 0.2 | 「分工平均：每人負載率在 {最低}–{最高} 之間，沒有人超過可用時間」 |
| 沒有超載，相差 > 0.2 | 「分工有落差：負載率從 {最低} 到 {最高}，可以考慮調整」 |

負載率皆四捨五入到小數 2 位。落差情況不寫姓名，避免變成排名。

**畫面呈現原則**：
- 只呈現負載率與工時，不做排名、排序，也不加「最忙」「最閒」等標籤。
- 長條圖依組員名單順序排列，不依負載率排序。
- 每位組員的負載率旁以文字顯示算式，字串由 `format_load_formula` 產生：
  - 格式：`負載率 = 已分配工時 ÷ 可用工時 = W ÷ C = L`。
  - W、C 四捨五入到小數 1 位，整數不顯示小數點；L 用 W、C 原值相除後四捨五入到小數 2 位。
  - 例：W = 12、C = 15 →「負載率 = 已分配工時 ÷ 可用工時 = 12 ÷ 15 = 0.80」。
  - C = 0 時不顯示算式，改顯示「無可用工時」。

### 4.5 完成率

- 每人完成率 = 該組員 `status` 為 `"done"` 的任務工時 ÷ 該組員的 W_i；W_i = 0 時顯示「—」。
- 全組完成率 = 所有已完成任務工時 ÷ 所有已指派任務工時；沒有已指派任務時顯示「—」。
- 完成率只顯示，不影響分配。

### 4.6 拆分與協作任務

**拆給幾人**（`split_task(tasks, task_id, parts=2)`）：

- 每份工時：第 2 份以後每份 = 原工時 ÷ 份數，無條件捨去到 0.5 的倍數；第 1 份 = 原工時 − 其他各份總和。任何一份小於 0.5 時無法拆分，回傳原 list。
- 名稱加「（第幾份/份數）」，例如「寫報告（1/3）」；加上後超過 30 字時，先把原名稱截短再加。
- 第 1 份沿用原任務的 id、負責人、固定、狀態與其他欄位；其他各份用 `next_task_id` 依序產生 id，未指派、未固定，`status` 為 `"todo"`、`actual_hours` 為 null，類型與截止日照原任務。
- 所有份的 `group` 設為原任務的 id。

**全員參與**（`copy_task_for_all(tasks, task_id, member_ids)`）：每個人都要花同樣時間的任務，例如上台排練、小組討論。

- 原任務改名加「（全員）」，指派給 `member_ids` 的第一位並固定；其餘每人各新增一份，工時、類型、截止日相同，指派給他並固定。
- 所有份的 `group` 設為原任務的 id。`member_ids` 由畫面傳入（`active` 的組員，依名單順序）。

兩種協作最後都是一般的單人任務，分配規則與指標不變。群組摘要把同一 `group` 的任務合併顯示。

### 4.7 專題進行中（追進度）

**專題進行中**：今天晚於起始日、不晚於截止日，**且**至少有一個任務已經有負責人時，分頁 3 顯示追進度區塊（3.1）。只滿足日期條件但還沒分配過時（例如第一次使用就把起始日填成過去的日期），仍是一般的分工流程。

**週次**：第幾週 =（今天 − 起始日）的天數 ÷ 7 取整數 + 1；總週數 =（截止日 − 起始日 + 1）的天數 ÷ 7 無條件進位。今天早於起始日顯示「尚未開始」，晚於截止日顯示「已過截止日」；側欄、主畫面頂端與 AI 對話的專題背景都用這個算法。

**總負擔**（`calc_total_burden`）：每人已完成任務的 `actual_hours`（沒填用 `est_hours`）＋ 未完成任務的 `est_hours`。總負擔率 = 總負擔 ÷ C_i（整段期間的可用工時）。前面多做的人，總負擔率較高，後面就少分。

**剩下的時間**：R_i = 從今天到截止日的可用工時；r_i = 該組員未完成任務（進行中＋未開始）的工時。r_i > R_i 代表他剩下的時間做不完自己的任務。

**落後判定**：全組 Σr ÷ ΣR > 1 時判定落後，並顯示「還差 Σr − ΣR 小時：延後截止日、刪減任務或請大家增加時間」。

**低估提醒**：工時估太少要等任務完成才看得出來，所以用過去的經驗提早提醒。組員的 `estimate_bias`（第 6 節第 3 項）大於 1 時，把他的 r_i 乘上這個比值；r_i ≤ R_i 但乘上後 > R_i 時，提醒「○○過去完成的任務平均多花 X%，照這個經驗，剩下的任務約需 Y 小時，超過他剩下的 Z 小時，可能做不完」。只提醒，不改工時，也不影響重排。

**最少變動重排**（`reassign_unfinished(tasks, members, start, today, deadline)`，`members` 為補好有效時數的組員）：

1. 只移動「未開始」、未固定的任務；進行中與已完成的任務不換人。原本沒有負責人的未開始任務也要分配。
2. 依組員名單順序處理每位 r_i > R_i 的組員：當他仍做不完且還有可移動的任務時，從他的可移動任務中挑「工時 ≥ 超出量（r_i − R_i）的最小任務」；沒有這種任務就挑工時最大的任務。
3. 把這個任務交給另一位 R_j > 0 的組員：條件是 r_j 加上這個任務後不超過 R_j；符合條件者中選「接下後總負擔率最低」者，並列依 4.3 第 4 步。沒有人符合時停止處理這位組員。
4. 原本沒有負責人的未開始任務，依工時由大到小，用第 3 步的方式分配。
5. 回傳 dict（任務 id → 新組員 id），只含要換人或新指派的任務。空 dict 代表不需要或無法調整。

畫面列出要移動的任務與前後比較；按「採用」才透過 `update_tasks` 寫入（可復原）。回傳空 dict 且仍有人做不完時，說明原因與下一步。

---

## 5. AI 的角色與邊界

### 5.1 分工

| 環節 | AI 做什麼 | Python 做什麼 | 人做什麼 |
|---|---|---|---|
| 任務拆解與工時估計 | 依專題描述、附件、截止日、人數與擅長分布，拆成 5–15 個任務、估工時並標類型；補充模式只補缺少的任務 | 寬鬆解析、逐項驗證、標示「AI」 | 修改、刪除、補充任務 |
| 估計待估工時 | 依專題描述替只有名稱的任務估工時 | 只補工時為 null 的任務 | 檢查並修改 |
| 任務對話 | 依要求提出修改後的任務清單 | 驗證並顯示差異 | 按「套用」才寫入 |
| 解析可用時間 | 把「週三週五晚上各 3 小時，12/1 要考試」轉成每週小時與請假日期 | 寬鬆解析、驗證範圍與日期 | 檢查後即存 |
| 分工意見 | 依分工摘要回答組長的問題，可提出換人建議 | 驗證建議（任務與組員對得到、未完成、組員仍參與），算出套用後的負載率與白話總結 | 看過效果後按「套用」或「不要」 |
| 解釋重排原因 | 用白話說明為什麼建議調整 | 計算重排結果與前後指標，AI 只能引用這些數字 | 決定是否採用 |

### 5.2 邊界與防護

- 自動分配由 Python 計算，AI **不計算**任何指標；所有數字由 Python 算出並可手算驗證。AI 提出的任務修改與換人建議都只是提議：程式先顯示套用後的效果，組長按「套用」才寫入，且可復原。
- AI 只能回傳 JSON（對話回覆也包在 JSON 裡）；程式用 `try/except` 解析，逾時、超過額度、沒有金鑰或完全看不懂時退回手動輸入。
- 送給 AI 的內容：專題描述、截止日、組員人數、組員姓名與擅長項目、現有任務、上傳的檔案（文字檔先取出文字，圖片原樣送出）、可用時間描述句、分工摘要、重排前後的分配與指標。**不做去識別化**：組員姓名原樣送出，告知彈窗如實說明（5.6）。
- API 金鑰放 `.env`，`.env` 列入 `.gitignore`，不寫進程式、不上傳、不放進備份檔。

### 5.3 提示詞

所有提示詞的開頭都加一句「請用繁體中文回答。」。

提示詞含 JSON 範例的大括號，組字時用 `str.replace`，或把 `{`、`}` 寫成 `{{`、`}}`，避免 `str.format` 出錯。

**任務拆解**（`build_task_prompt(description, deadline, member_count, weeks, skill_counts, existing_titles, attachment_text, mode)`）

```text
你是大學課堂專題的專案助理。以下是一個 {member_count} 人小組的專題，
距離截止日 {deadline} 還有 {weeks} 週。
組員擅長：{skill_counts}
請把專題拆成 5 到 15 個任務，估計每個任務需要的工作小時
（0.5 到 20 之間，以 0.5 為單位），並從下列類型選一個最接近的：
資料蒐集、文書撰寫、簡報製作、上台報告、程式開發、美編設計、統整協調。

只回傳 JSON，不要任何說明文字，格式如下：
{"tasks": [{"title": "任務名稱，30 字以內", "est_hours": 3, "category": "資料蒐集"}]}

專題描述：
{description}

附件內容：
{attachment_text}
```

- `weeks` =（截止日 − 今天）的天數 ÷ 7，無條件進位，最少為 1，由 `ui/tasks` 計算後傳入。
- `skill_counts` 為 dict（類型 → 人數），組成「簡報製作 2 人、程式開發 1 人」；空 dict 時整行不放。
- `attachment_text` 為空字串時，「附件內容」兩行不放。圖片不放進提示詞，由 `call_ai` 的 `images` 送出。
- `mode` 為 `"add"`（補充缺少的任務）時，把「請把專題拆成 5 到 15 個任務」換成「目前已有下列任務：{existing_titles 以頓號連接}。請只補上還缺少的任務（最多 10 個），不要重複已有的任務」；`mode` 為 `"replace"` 時不放現有任務。

**估計待估工時**（`estimate_hours_with_ai(description, titles)`）

```text
以下是一個大學課堂專題的部分任務，請估計每個任務需要的工作小時
（0.5 到 20 之間，以 0.5 為單位）。

只回傳 JSON，格式如下：
{"hours": {"任務名稱": 3}}

專題描述：{description}
任務：{titles 以換行列出}
```

**AI 對話的共同規則**（任務對話與分工意見都適用）

AI 服務本身不會記得上一次的對話，每次送出都是獨立的請求；「接續對話」是由程式每次把需要的內容全部重新送出。每次送出的內容依序是：

1. **專題背景**（`build_chat_context` 產生，每次用當下最新的資料重新產生）：
   - 專題名稱、描述、專題期間、今天是第幾週
   - 每位組員：姓名、每週可用小時（沒填的寫「沒填，以 X 小時估算」）、擅長項目、是否參與、加入日期
   - 目前的任務表：每個任務的 id、名稱、工時（待估寫「待估」）、類型、截止日、負責人（沒有寫「尚未指派」）、狀態、是否固定、實際工時，例如「T3 訪談｜4 小時｜資料蒐集｜12/10 前｜小明｜進行中｜固定」
   - 每人的可用工時與負載率（還沒分配時寫「尚未分配」）
2. **附件文字**（只有任務對話；分頁 1 這次上傳檔案取出的文字，沒有就不放；圖片不重送）
3. **最近 10 輪對話**（1 輪 = 組長一句 + AI 一句；常數 `MAX_CHAT_ROUNDS = 10`，定義在 `ai/chat.py`；畫面仍顯示完整紀錄，只是送出時只取最後 10 輪）
4. **這次的訊息**

**對話紀錄**存在各分頁自己的 key（`tasks_chat_history`、`metrics_chat_history`），格式為 `[{"role": "user" 或 "assistant", "content": 文字}]`，只保留在這次使用中，不存進 `data/`，重新整理就清空。對話區有「清除對話」按鈕。

**套用結果寫進紀錄**：組長按「套用」或「不要」時，在紀錄加一筆 `role` 為 `"user"` 的說明，讓 AI 下一輪知道結果，例如「（組長已套用：寫報告 → 小華）」「（組長沒有套用這次的建議）」。

**任務對話**（`chat_about_tasks(history, context, tasks, message, attachment_text="")`）：依上述規則組出提示詞，要求回傳 `{"reply": "回覆文字", "tasks": [...] 或 null}`；`tasks` 不是 null 時代表 AI 提出的完整新任務清單（每項含 `id`、`title`、`est_hours`、`category`），提示詞說明「現有任務保留原本的 id，新任務的 id 填 null；沒列出的任務代表刪除；固定的任務必須原樣保留」。程式依 id 對應：
- id 對得到現有任務：沿用原任務的負責人、狀態、實際工時等其他欄位，只更新 `title`、`est_hours`、`category`；工時有變時 `est_source` 改為 `"ai"`。
- id 是 null 或對不到：當成新任務，用 `next_task_id` 產生 id，其他欄位照 5.4 的預設值。
- 現有任務沒出現在清單中：刪除；但固定的任務（被改動或刪除）一律以原任務放回。
- 畫面列出新增、刪除、修改的任務；刪除的任務中有已完成的時，在差異中標出。

**分工意見**（`chat_about_assignment(history, context, message, tasks, members)`）：依上述規則組出提示詞，要求回傳 `{"reply": "回覆文字", "changes": [{"task": "任務 id", "to": "組員姓名"}]}`（任務用 id，因為任務名稱可能重複）；沒有換人建議時 `changes` 為空 list。提示詞說明「你只能提出建議，由組長確認效果後決定是否套用；已完成的任務不要移動」。

**可用時間解析**（`build_availability_prompt(text, start, deadline)`）

```text
專題期間是 {start} 到 {deadline}。請把下面這句話轉成可用時間：
每週可投入的總小時數，以及期間內完全不能工作的日期。
句子沒提到的部分不要自行假設；無法判斷每週小時數時填 null。
每週固定不能工作的日子（例如「週末要打工」）不要列成日期，
請直接反映在每週小時數裡；只列出特定日期的整天缺席（例如考試、出遊）。

只回傳 JSON，不要任何說明文字，格式如下：
{"weekly_hours": 6, "unavailable_dates": ["2026-12-01"]}

句子：{text}
```

### 5.4 AI 回應解析與驗證

**解析**（所有 AI 函式共用）：去掉前後空白與 Markdown 程式碼區塊標記後先試 `json.loads`；失敗時取出回應中第一個 `{` 到最後一個 `}`（或 `[` 到 `]`）之間的文字再試一次。

**任務**（`normalize_task(task)` → `(dict 或 None, 訊息)`）

| 欄位 | 規則 |
|---|---|
| `title` | 字串，去除前後空白；空字串不合法；超過 30 字截斷為 30 字 |
| `est_hours` | 也接受 `hours`、`estimated_hours` 鍵；數字或數字字串（如 `"3"`、`"3 小時"` 取出數字）；四捨五入到 0.5 的倍數（2.25 → 2.5）；小於 0.5 不合法；大於 20 改為 20 |
| `category` | 在 `CATEGORIES` 內才保留，否則為 null |

`split_tasks_with_ai` 的整體規則：
- 回應頂層可以是 `{"tasks": [...]}` 或直接是 list。
- 合法任務超過 15 個時只取前 15 個，並提示「AI 給了 N 個任務，只保留前 15 個」。
- 名稱重複的任務只保留第一個。
- 有任務不合法時提示「AI 回應有 N 個任務看不懂，已略過」。
- 有回應但沒有任何合法任務時回傳 `([], ["AI 的回應看不懂，請手動新增任務或再試一次"])`。
- 沒有回應時依 `call_ai` 的錯誤種類回傳對應訊息（下表），任務清單為空 list。

**錯誤種類與訊息**（所有 AI 函式共用；`call_ai` 回傳錯誤種類，各函式轉成訊息）

| 錯誤種類 | 什麼情況 | 訊息 |
|---|---|---|
| `"no_key"` | `.env` 沒有設定完整 | 「還沒設定 AI 金鑰，請見 README 的「AI 設定」，或改用手動輸入」 |
| `"quota"` | 服務回傳 429（超過免費額度或每分鐘次數） | 「AI 免費額度暫時用完，請過一分鐘再試，或改用手動輸入」 |
| `"timeout"` | 超過逾時秒數 | 「AI 回應太久，請稍後再試，或改用手動輸入」 |
| `"error"` | 其他連線或服務錯誤 | 「AI 沒有回應，請手動新增任務或稍後再試」（其他功能把「手動新增任務」換成對應的手動操作） |

之後由 `merge_ai_tasks`（`logic/task_ops.py`，B；不 import `ai/`）補上 `id`、`est_source: "ai"`、`assignee: null`、`locked: false`、`status: "todo"`、`actual_hours: null`、`due_date: null`、`group: null`、`depends_on: []`。

**可用時間**（`validate_availability`）

| 欄位 | 規則 | 不合法時 |
|---|---|---|
| `weekly_hours` | 數字或數字字串（「6小時」取 6）；0–60；大於 60 改為 60 並提示「每週超過 60 小時，已改為 60」 | 欄位留空（null），提示「請手動填寫每週可用小時」 |
| `unavailable_dates` | list；接受 `YYYY-MM-DD`、`M/D`、`M-D`（補上讓日期落在專題期間內的年份；期間跨年時起始日與截止日的年份都試）；去除重複；落在專題期間內 | 不合法的日期丟棄並提示 |

### 5.5 AI 供應商

使用 Google AI Studio 的 Gemini API 免費額度，以 `openai` 套件呼叫；`call_ai` 從 `.env` 讀取三個值，不寫死在程式裡。

| 服務 | `AI_BASE_URL` | `AI_MODEL` | `AI_API_KEY` | 注意 |
|---|---|---|---|---|
| Google AI Studio（Gemini API 免費額度） | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.1-flash-lite` | AI Studio 產生的 API 金鑰 | 條款要求使用者年滿 18 歲；免費額度送出的內容，Google 會用於改進其產品 |

- **選定方式**：原本的另一個候選 GitHub Models 已於 2026/7/30 停止服務，因此直接選定 Gemini。D 於 11/27 實測：準備 3 段專題描述與 5 句可用時間描述，先由組員寫出正確答案，再檢查回傳 JSON 通過驗證的比例、可用時間解析相符的句數、任務合理度（4 人各自評分 1–5）與回應時間（超過 15 秒視為失敗）。結果：可用時間 5 句中 4 句符合，1 句逾時；3 段任務描述都產生合法任務，合理度平均 4.5／5。詳細數字見 `docs/ai-log/D.md`。
- **呼叫參數**：要求 JSON 格式回應（`response_format={"type": "json_object"}`）；`reasoning_effort` 設為最低；逾時 15 秒，有附件文字或圖片時放寬到 30 秒；圖片以 base64 的 `image_url` 放進同一則訊息。
- **請求大小限制**：附件文字合計最多 8,000 字，超過時截斷並提示「附件文字太長，只送出前 8,000 字」；圖片最多 3 張、每張最多 4 MB，超過的不送出並提示。限制由 `ui/tasks` 在送出前處理。
- **備案**：Gemini 無法使用時，AI 按鈕停用，全部以手動輸入完成；之後若有其他支援 OpenAI 相容格式的服務，只需改 `.env`。
- **開發用的 AI 程式助手**：每人自選，例如 GitHub Copilot（GitHub Education 學生方案）、Claude 或自己訂閱的其他 AI；使用紀錄一律記入自己的 `docs/ai-log/代號.md`（10.2）。作品內的 AI 一律用上表的服務，不使用個人訂閱。

### 5.6 資料使用告知（彈窗內容）

第一次開啟時，或 `settings` 的 `notice_version` 小於目前版本（常數 `NOTICE_VERSION = 2`，定義在 `app.py`；告知內容改變時加 1）時，以 `st.dialog(dismissible=False)` 顯示，沒有關閉鈕，使用者選擇後才進入主畫面；選擇結果與目前的 `notice_version` 存在 `data/settings.json`，之後不再跳出；側欄「資料使用說明」按鈕可再次打開彈窗並重新選擇，新選擇覆寫 `settings`。

```text
FairSplit 會記錄哪些資料
・專題描述、任務、組員名稱與可用時間，每次修改後自動存在這台電腦的 data/ 資料夾，不會上傳。
・使用 AI 功能時，會把專題描述、上傳的檔案與圖片、任務、組員姓名與擅長項目、
  截止日與可用時間描述句送到 Google Gemini API（5.5）。
・Google 可能使用送出的內容改進其產品；圖片與檔案會原樣送出，請先裁掉不想送出的內容。
・可用時間只用於計算工時，不顯示原因，也不做個人排名。
・可以隨時下載備份；刪除 data/ 資料夾或按「新專題」即可清除全部資料。

[同意並開始]   [不使用 AI，只用手動輸入]
```

---

## 6. 第二版功能（已完成）

1. **落後判定與重排建議**：規則見 4.7。
2. **任務依賴**：`depends_on` 與拓撲排序（`topo_order`）；偵測循環依賴並指出是哪幾個任務。只做函式與測試，畫面不提供 `depends_on` 的編輯欄位。
3. **實際工時校正**：任務完成後在分頁 3 的指派表填 `actual_hours`；統計每位組員「實際 ÷ 估計」平均（`estimate_bias`），在分頁 3「詳細數據」提示偏差，供下次估計參考。
   - 只統計狀態為已完成、有負責人、`actual_hours` 不是 null、`est_hours` > 0 的任務；先算每個任務的「實際 ÷ 估計」，再對同一位組員取平均（比值的平均，不是總實際 ÷ 總估計）。沒有這類任務的組員不列入結果。
   - 顯示：偏差 =（平均比值 − 1）× 100，取整數。大於 0 顯示「過去平均多花 30%」，小於 0 顯示「過去平均少花 20%」，取整後為 0 顯示「與估計相近」，沒有資料顯示「尚無紀錄」。驗收案例 23。
4. **AI 解釋重排原因**：`explain_reassign_with_ai` 用組員姓名說明，只引用 Python 算出的數字。

---

## 7. Demo 與成果驗證

### 7.1 3 分鐘 Demo 腳本

使用 `data/demo/` 的固定資料（側欄「試用範例」載入，日期自動平移到今天附近）：4 人中 3 人的可用時間已預先填好，第 4 人留空。「切到第 2 週」用「試用範例」的「專題進行中（第 2 週）」。

| 時間 | 畫面 | 講什麼 |
|---|---|---|
| 0:00–0:30 | 標題頁 | 問題：分工靠感覺，截止前才發現負擔不均；引用 1–2 句訪談原話與訪談人數 |
| 0:30–2:00 | 操作畫面 | 上傳課程公告截圖 → 「AI 拆任務」→ 改一個工時 → 第 4 人留空也能算 → 按「分配」→ 看白話總結、長條圖與佔比 → 把一個任務改給別人並固定，指標即時變化 → 依組員查看 → 複製摘要 → 切到「第 2 週」：有人請假，最少變動重排 |
| 2:00–2:30 | 試用結果 | 一組試用小組原本分工的負載率（標出超載者）與工具建議並排，以及 7.2 的判準結果 |
| 2:30–3:00 | 收尾 | 和直接問 ChatGPT 差在哪：數字由程式算、可重現、可固定；專題進行中依實際工時調整 |

備案：AI 現場失敗時改示範手動輸入；另錄一支完整 Demo 影片。

### 7.2 影響力判準

判準在試用前訂定；試用後由 C 把結果寫入 `docs/trials.md` 並 commit，未達成也照填。

| 指標 | 怎麼測 | 判準 |
|---|---|---|
| 超載偵測 | 找 2–3 組進行中的小組，輸入他們的任務、估計工時、每人可用時間與目前分工，看工具標出哪些組員超載（L > 1） | 被標出超載的組員中，過半本人確認負擔確實過重 |
| 行動改變 | 看完工具建議後問：「你們會依建議調整分工嗎？」（會／部分會／不會） | 過半小組選「會」或「部分會」 |
| 分工會議時間 | 試用者自評：用工具前後，分工討論花幾分鐘 | 只記錄，不設判準 |
| 本組自用 | 用本工具分配本專題的任務，第 4 週回顧每人實際負擔 | 只記錄，作為實際使用案例 |

---

## 8. 對應評分

### 8.1 課程分組專題評分

分組專題占學期成績 30%，內部比例如下。

| 項目 | 比例 | 本專題怎麼準備 | 對應章節 |
|---|---|---|---|
| 提案簡報 | 20% | 依辦法的四段架構製作 PowerPoint（見 8.2） | 1、2、7 |
| 專題成果報告（含 Demo） | 80% | 以下五項 | |
| └ 程式功能完整性與創新度 | 40% | 三大功能、驗收案例全通過、中文註解、README | 3、4、15.3、16、17 |
| └ AI 協作歷程 | 15% | 每人在 `docs/ai-log/代號.md` 每次用 AI 記一筆，寫出自己的判斷 | 5、10 |
| └ GitHub 協作歷程 | 15% | 每人一個分支、PR 合併、commit 訊息有意義 | 9.3 |
| └ 組內互評 | 10% | 每人負責固定的檔案與函式（16.2），貢獻在 commit 紀錄中看得見 | 16 |
| └ 期末發表 | 20% | 每人能解釋自己的函式；用 AI 以初學者角度出題自我檢查 | 7.1 |

### 8.2 提案簡報評分（課程沿用競賽五項標準，各 20%）

簡報採辦法建議的四段架構：封面 → 問題與需求 → AI 應用解決方案 → 預期成果與影響。

| 標準 | 本專題的對應 | 簡報頁 |
|---|---|---|
| 問題與需求 | 1.1 問題陳述、訪談人數與原話 | 2 |
| AI 創新應用 | AI 拆任務（含附件）、解析可用時間、對話修改、Python 算公平、人做決定（5.1） | 3–4 |
| 解決方案 | 2.1 流程圖、三大功能、貪心法、追進度、實際畫面；2.2 與現有做法比較、2.3 優勢與缺陷 | 5–7 |
| 影響力 | 7.2 判準與試用結果、本組自用案例 | 8 |
| 成果表達 | 7.1 Demo 腳本 | 全部 |

---

## 9. 時程與協作

### 9.1 時程

| 週次 | 日期 | 目標 | 檢查點 |
|---|---|---|---|
| 0 | 11/20–11/22 | 繳交 spec.md；A 建立 GitHub repo；A 產生所有函式的空殼與 `app.py` 框架，B 放好 `data/demo/` 範例資料（15.4） | `streamlit run app.py` 能開出完整畫面 |
| 1 | 11/23–11/29 | 每人把邏輯函式的空殼換成真正的程式；決定 AI 供應商（11/27 選定 Gemini）；每人訪談 2 位 | 案例 1–4、6、7、9、17–22 通過 |
| 2 | 11/30–12/06 | 完成畫面與第二版；v2.0 規格定案（11/30）；B、C、D 實作 v2.0 的邏輯與 AI 函式並合併；A 實作不依賴他人的部分（讀檔相容、備份、使用教學） | 案例 1–49 通過 |
| 3 | 12/07–12/13 | A 完成分頁 2、分頁 3 與追進度畫面；整合測試；找 2–3 組同學試用並把 7.2 結果寫入 `docs/trials.md`（C） | 全部案例通過；試用紀錄 |
| 4 | 12/14–12/20 | 修正試用回饋；每人完成自己負責的簡報頁（16.2）；A 錄 Demo 影片；發表練習 | 每人能 1 分鐘講完自己的函式 |

### 9.2 進度落後時的取捨

依序延後到試用後：分頁 1、3 的 AI 對話 → pptx 上傳 → 全員參與。其他功能都要在試用前完成。

### 9.3 GitHub 協作規範

- `main` 分支只放能執行的版本；每人在 `feat-<組員代號>-<功能>` 分支開發，例如 `feat-B-assign`。
- 每完成一個功能就發 Pull Request，至少一位其他組員看過再合併。
- commit 訊息用中文寫「做了什麼」，例如「新增 gini 函式與案例 1、2 測試」。
- 程式以外的成果（訪談彙整、試用紀錄、AI 實測、AI 協作紀錄）也寫進 `docs/` 並由負責人自己 commit，讓每人的貢獻都在 commit 紀錄中看得見。
- 只修改自己負責的檔案；要改別人的檔案，先請負責人改。
- 合併前在本機執行 `python run_tests.py`，全部通過才發 PR。

### 9.4 完成定義（每個函式）

1. 名稱、參數、回傳和所在檔案與第 16 節一致。
2. 有中文註解。
3. 對應的驗收案例通過。
4. 負責人能不看程式說出每一行在做什麼。
5. 用過 AI 的話，自己的 `docs/ai-log/代號.md` 有一筆紀錄。

---

## 10. 負責任使用 AI

### 10.1 原則

- **看懂才保留**：AI 產生的每段程式都要能解釋；看不懂就請 AI 逐行說明，還是不懂就不用。
- **不讓 AI 編數字**：訪談人數、試用成效都自己測。
- **誠實標示**：README 與簡報註明哪些部分有 AI 協助；告知彈窗如實說明會送給 AI 的內容（5.6）。
- **權利與正確性**：使用第三方圖片、圖示要符合授權；AI 產生內容的正確性由小組負責。

### 10.2 AI 協作紀錄格式

每人一個檔案：`docs/ai-log/A.md`～`D.md`，只有本人修改與 commit，編號各自從 #1 起算。`docs/ai-log.md` 是目錄，連到四個檔案。「我們的判斷」與「學到什麼」寫自己對 AI 產出的接受、修改或否決與原因。

```markdown
## 紀錄 #1｜2026-11-17｜規格書｜Claude

- **我的提問**：（完整貼上提示詞）
- **使用的技巧**：賦予角色、明確限制、結構化輸出……
- **AI 幫了什麼**：具體產出了什麼
- **我們的判斷**：改了什麼、為什麼
- **學到什麼**：下次會怎麼問
```

---

## 11. 風險與對策

| 風險 | 對策 |
|---|---|
| 實作中途累積大量小錯誤 | 每個功能完成就合併並跑 `run_tests.py`（9.3） |
| AI 工時估得離譜 | 提示詞帶入專題背景、附件與擅長分布（5.3）；工時可編輯並標「AI」 |
| 便宜模型回應格式不穩 | 寬鬆解析（5.4）；錯誤訊息分清楚「沒回應」與「看不懂」 |
| AI 解析可用時間出錯 | 解析結果填進欄位讓人檢查；不合理的值由 5.4 驗證剔除 |
| AI 無法使用（金鑰、額度、格式） | 全部功能都能手動輸入；備案見 5.5 |
| 公平指標被當成監控 | 不排名（4.4）；摘要預設只列誰做什麼；訪談 Q3 確認接受度 |
| 組員不願填可用時間 | 留空也能算（4.2）；可以只講一句話 |
| 重排打亂已公布的分工 | 分配過後只分配未指派的任務；追進度採最少變動重排；都可復原 |
| 資料遺失 | 自動存檔、讀檔相容、備份下載與還原、偵測檔案在別處被改過 |
| 整合時函式對不上 | 以第 16 節與 15.2 為準；介面變更由 A 決定（16.1） |

---

## 12. 不做的事

- 不依「貢獻價值」或「努力程度」替組員排名。
- 不自動從 GitHub、LINE 或任何平台讀取個人活動資料。
- 不做登入、多人即時同步與手機 App。
- 不自動覆蓋分工結果：分配與重排都要使用者按下按鈕才執行，且可復原。

---

## 13. 技術與限制

| 項目 | 規定 |
|---|---|
| 語言與框架 | Python 3.10 以上 + Streamlit 1.48 以上（需要 `st.dialog` 的 `dismissible` 參數、`st.data_editor`） |
| 資料儲存 | JSON 檔，不用資料庫 |
| 開發時程 | 2026-11-21 至 2026-12-20 |
| 套件 | `streamlit`、`pandas`（搭配 `st.data_editor` 與圖表）、`altair`（隨 Streamlit 安裝，長條圖用）、`python-dotenv`、`openai`（呼叫 5.5 選定的 AI 服務）、`pypdf`（讀 pdf 文字）、`python-pptx`（讀 pptx 文字）；標準庫用 `json`、`datetime`、`pathlib`、`math`、`os`、`sys`、`subprocess`、`base64`、`re`。新增其他套件時更新 `requirements.txt` 與本表 |
| 程式風格 | 每個函式開頭用中文註解寫「做什麼、輸入、輸出」；變數用英文、有意義的名稱 |
| 編碼 | 所有 `open()` 一律加 `encoding="utf-8"`（Windows 預設 cp950 會讀錯中文） |
| 檔案路徑 | 只在 `app.py` 定義 `DATA_DIR = Path(__file__).parent / "data"`，以參數傳給其他函式；`.env` 由 `ai/client.py` 以 `Path(__file__).resolve().parent.parent / ".env"` 讀取。從其他資料夾啟動也讀得到 |

**給 AI 程式助手的固定前提**（不論使用哪一種 AI，實作時都貼在提示詞開頭，並附上 spec.md 全文或檔案）：

```text
請依照 spec.md 實作。套件以 spec.md 第 13 節為準，
每個函式加中文註解。函式名稱、參數與所在檔案必須和第 16 節完全一致，
分頁之間只透過 15.2 列出的 st.session_state key 交換資料。
這次只修改 ＿＿＿（例如 logic/planner.py），不要動其他檔案。
```

---

## 14. 資料格式

以下日期皆為範例。

### `data/project.json`

```json
{"name": "範例專題", "description": "做一個 Streamlit 校園小工具……", "start": "2026-11-23", "deadline": "2026-12-18"}
```

### `data/members.json`

```json
{
  "members": [
    {"id": "m1", "name": "組員甲", "weekly_hours": 8, "unavailable_dates": ["2026-12-01"], "active": true, "skills": ["簡報製作"], "joined": null},
    {"id": "m2", "name": "組員乙", "weekly_hours": null, "unavailable_dates": [], "active": true, "skills": [], "joined": "2026-11-30"}
  ]
}
```

### `data/tasks.json`

```json
{
  "tasks": [
    {
      "id": "T1",
      "title": "整理問題陳述與訪談",
      "est_hours": 3,
      "est_source": "ai",
      "category": "資料蒐集",
      "due_date": "2026-12-05",
      "group": null,
      "assignee": null,
      "locked": false,
      "status": "todo",
      "actual_hours": null,
      "depends_on": []
    }
  ]
}
```

### `data/settings.json`

```json
{"notice_accepted": true, "notice_version": 2, "ai_enabled": true, "tutorial_seen": true}
```

### 欄位規則

| 欄位 | 型別 | 允許值 |
|---|---|---|
| 任務 `id` | str | `T` + 流水號，不重複 |
| 組員 `id` | str | `m` + 流水號，新增組員時產生，不重複 |
| `est_hours` | float 或 null | 0.5–20；null 代表待估，不參與分配 |
| `est_source` | str | `"ai"`、`"manual"` |
| `category` | str 或 null | `CATEGORIES` 其中之一 |
| `due_date` | str 或 null | 填寫時限專題期間內；之後改了專題日期而落到期間外時保留原值，由畫面提示；只用於顯示與排序，不影響分配 |
| `group` | str 或 null | 協作任務的原任務 id（4.6） |
| `assignee` | str 或 null | 某位組員的 `id` |
| `locked` | bool | `true` 表示「固定」：手動指定，不參與自動分配與重排 |
| `status` | str | `"todo"`、`"doing"`、`"done"`；畫面顯示為「未開始／進行中／已完成」 |
| `actual_hours` | float 或 null | 實際花的時間，在分頁 3 的指派表填 |
| `depends_on` | list | 其他任務的 `id` |
| `weekly_hours` | float 或 null | 0–60；null 代表沒填（4.2） |
| `unavailable_dates` | list | 請假日期 |
| `active` | bool | false 代表不再參與或這段期間不參與 |
| `skills` | list | `CATEGORIES` 的子集合 |
| `joined` | str 或 null | 加入日期；null 代表從起始日開始 |
| `notice_accepted` | bool | 是否已看過資料使用告知 |
| `notice_version` | int | 看過的告知版本；小於 `NOTICE_VERSION` 時再跳一次（5.6）；舊檔沒有這個欄位時視為 1 |
| `ai_enabled` | bool | `false` 時停用所有 AI 按鈕 |
| `tutorial_seen` | bool | 是否已看過使用教學 |
| 日期 | str | `YYYY-MM-DD` |

組員資料不存可用時間描述句、原因或備註。

**讀檔相容**（`normalize_data`）：讀入時補齊上表所有欄位的預設值；刪除舊版欄位 `project_type`、`member_level`、`preferred`；`weekly_hours` 為 0 的轉成 null；`est_hours` 不是數字的轉成 null。

檔案不存在或內容損壞時，`load_json` 回傳預設空結構（如 `{"tasks": []}`）；內容損壞時先把原檔改名為 `.bak`（例如 `tasks.json.bak`）保留，避免被自動存檔覆蓋。

**備份檔**（`build_backup`）：一個 JSON 檔，`{"app": "FairSplit", "version": 2, "project": {...}, "members": [...], "tasks": [...]}`，不含 `settings` 與 API 金鑰。

`data/demo/` 放 `project.json`、`members.json`、`tasks.json` 三個新格式的範例檔（不含 `settings.json`）。

---

## 15. 檔案結構與模組邊界

### 15.1 檔案結構

每個 `.py` 檔只有一位負責人。

```text
python-2-fairsplit/
├─ app.py                # 主程式：初始化、側欄、分頁、告知彈窗、自動存檔（A）
├─ run_tests.py          # 依序執行四個測試檔（B）
├─ logic/                # 純邏輯，不 import streamlit
│  ├─ __init__.py
│  ├─ storage.py         # 讀寫 JSON（A）
│  ├─ members.py         # 組員 id、刪除組員、解析貼上的姓名（A）
│  ├─ export.py          # 備份、讀檔相容、純文字摘要、AI 對話的專題背景（A）
│  ├─ capacity.py        # 有效時數、可用天數與可用工時（B）
│  ├─ validators.py      # 可用時間與日期的驗證（D）
│  ├─ planner.py         # 排序、分配與重排（B）
│  ├─ task_ops.py        # 任務 id、類型清單、拆分、協作與合併 AI 任務（B）
│  └─ fairness.py        # 負載率、公平指標、佔比與總負擔（C）
├─ ai/                   # AI 呼叫，不 import streamlit
│  ├─ __init__.py
│  ├─ client.py          # 共用的 AI 呼叫與回應解析（D）
│  ├─ tasks.py           # AI 拆任務、估工時、驗證與重排說明（D）
│  ├─ availability.py    # AI 解析可用時間（D）
│  ├─ files.py           # 從上傳檔案取出文字（D）
│  └─ chat.py            # 任務對話與分工意見（D）
├─ ui/                   # 畫面，只有這個資料夾與 app.py 可以 import streamlit
│  ├─ __init__.py
│  ├─ guide.py           # 使用教學（A）
│  ├─ tasks.py           # 分頁 1「任務」（D）
│  ├─ availability.py    # 分頁 2「可用時間」（A）
│  ├─ assign.py          # 分頁 3 上半：分配、依人查看、摘要（A）
│  ├─ metrics.py         # 分頁 3 下半：圖表與指標（C）
│  ├─ state.py           # 共用狀態寫入：update_tasks、復原、重算可用工時（A）
│  └─ reassign.py        # 分頁 3：追進度與重排（A）
├─ tests/
│  ├─ __init__.py
│  ├─ test_a.py          # A 的驗收案例
│  ├─ test_b.py          # B 的驗收案例
│  ├─ test_c.py          # C 的驗收案例
│  └─ test_d.py          # D 的驗收案例
├─ data/
│  ├─ project.json
│  ├─ members.json
│  ├─ tasks.json
│  ├─ settings.json
│  └─ demo/              # Demo 與開發用的固定範例資料（B）
├─ docs/
│  ├─ spec.md
│  ├─ ai-log.md          # AI 協作紀錄目錄（A）
│  ├─ ai-log/            # 每人一個檔：A.md、B.md、C.md、D.md（各自負責）
│  ├─ interviews.md      # 去識別化訪談紀錄（C 彙整）
│  └─ trials.md          # 試用紀錄與 7.2 判準結果（C）
├─ .streamlit/
│  └─ config.toml        # 關閉 Streamlit 匿名使用統計（A）
├─ .env                  # API 金鑰，不上傳
├─ .env.example          # AI_BASE_URL、AI_MODEL、AI_API_KEY 三個欄位的範本，可上傳
├─ .gitignore            # 排除 `.env`、`data/*.json` 與 `data/*.bak`（只排除 data/ 第一層，data/demo/ 會上傳）
├─ requirements.txt
└─ README.md             # A
```

**分層規則**：
- 只有 `app.py` 與 `ui/` 可以 `import streamlit`；`logic/` 與 `ai/` 一律不 import，只用參數輸入、回傳值輸出。
- 依賴方向只能是 `app.py` → `ui/` → `ai/` → `logic/`：`logic/` 不 import `ai/` 或 `ui/`，`ai/` 不 import `ui/`。
- 匯入寫法統一為 `from logic.planner import assign_tasks`；每個資料夾放一個空的 `__init__.py`。
- 測試從專案根目錄以 `python -m tests.test_b` 執行（才找得到 `logic`、`ai`），`run_tests.py` 用 `subprocess` 依序執行四個測試檔，任一個失敗就回傳非 0。
- `ui/` 的檔案只負責畫面與 `session_state` 的寫入（寫入 `tasks` 一律透過 `ui/state.py` 的 `update_tasks`）：從 `st.session_state` 讀資料、呼叫邏輯函式、把結果寫回 `st.session_state`。
- `app.py` 只負責初始化與排版，呼叫各 `render_` 函式，不寫計算邏輯；畫出分頁前先呼叫 `refresh_capacities()`，讓三個分頁讀到的 `capacities` 都是最新的；分頁 3 依序呼叫 `render_reassign_section`（專題進行中才有內容）、`render_assign_section`、`render_metrics_section`。

### 15.2 共用資料（`st.session_state`）

各畫面區塊只透過下列 key 交換資料，不另外新增共用 key。

| key | 型別 | 寫入者 | 讀取者 |
|---|---|---|---|
| `project` | dict，格式同 `project.json` | `app.py` 側欄與 `ui/guide`（A）；`description` 由 `ui/tasks` 寫入（D） | A、C、D |
| `members` | `list[dict]`，格式同 `members.json` 的 `members` | `app.py` 側欄、`ui/guide`、`ui/availability`（A） | A、C、D |
| `tasks` | `list[dict]`，格式同 `tasks.json` 的 `tasks` | 一律透過 `update_tasks`（A）：`ui/tasks`（D）；`ui/assign`、`ui/reassign`、`ui/availability`（設為不參與）、側欄刪除組員與載入資料（A）；`ui/metrics` 套用 AI 換人建議，被換人的任務改 `assignee` 並設為固定（C） | A、C、D |
| `tasks_version` | int | 只由 `update_tasks` 在寫入 `tasks` 後加 1（A） | A、D（`data_editor` 的 `key` 加上此數字） |
| `undo` | dict 或 None：`{"label": "分配", "tasks": [...]}` | `update_tasks` 帶 `undo_label` 時存入寫入前的 `tasks`；沒帶 `undo_label` 的寫入（一般手動修改）設為 None，避免復原時吃掉後來的修改；載入試用範例、還原備份、新專題時設為 None（A） | A（「復原上一步」） |
| `capacities` | dict：組員 id → 可用工時 | `ui/state` 的 `refresh_capacities`，由 `app.py` 每次執行時在畫出分頁前呼叫，依 `members`（先經 `effective_hours`）與 `project` 重算（A） | A、C（`ui/metrics`）、D（`ui/tasks` 的 AI 對話專題背景） |
| `settings` | dict，格式同 `settings.json` | `app.py` 告知彈窗、`ui/guide`（A） | A、C、D（判斷 AI 按鈕是否停用） |

B 只寫 `logic/` 函式，不直接讀寫 `st.session_state`。

各 `ui/` 檔案只在自己檔案內使用的暫存 key（輸入元件的 `key`、確認彈窗的開關、對話紀錄等）不算共用 key，不必列入上表，但一律以檔名開頭，例如 `tasks_description`、`tasks_chat_history`、`availability_hours_m1`，不跨檔案讀寫。例外：側欄「試用範例」「還原備份」「新專題」會清掉上表以外的所有 key（對話紀錄、待套用的建議都在其中），並把 `undo` 設為 None，讓各分頁的輸入元件改從新資料讀值（輸入元件的寫法見 15.5）。

**自動存檔**：`app.py` 在每次執行的最後呼叫 `save_all`，只在 `project`、`members`、`tasks`、`settings` 和上次讀取或寫入時不同才寫回 `data/`。寫入前檢查檔案修改時間；檔案在本次讀取後被別處改過時不寫入，改為提示「資料在其他分頁被修改，請重新整理」。重新整理頁面後，`init_state` 從 `data/` 讀回資料並經 `normalize_data` 補齊欄位。

### 15.3 README 內容（A）

1. 專案簡介：一句話目標與三大功能
2. 安裝：Python 與 Streamlit 版本、`pip install -r requirements.txt`
3. AI 設定：複製 `.env.example` 為 `.env`，依 5.5 填入 `AI_BASE_URL`、`AI_MODEL`、`AI_API_KEY`，並說明如何取得金鑰與會送出哪些資料；不設定時以手動輸入使用
4. 執行：`streamlit run app.py`；測試：`python run_tests.py`
5. 檔案說明：15.1 的檔案與負責人
6. AI 協助標示：哪些程式與文件有 AI 協助，詳見 `docs/ai-log.md` 與 `docs/ai-log/` 各人的紀錄

### 15.4 平行開發方式

1. **規格定案**：A 依 16.1 定好所有函式的名稱、參數與回傳。
2. **各自實作**：B、C、D 依 16.1 實作邏輯與 AI 函式，用 `tests/test_<代號>.py` 單獨測試；A 同時實作不依賴他人的部分。
3. **合併順序**：B → C → D → A；A 的畫面最後接上，未合併前可先用空殼函式開發。

**相依關係**：

| 呼叫者 | 用到的函式 | 提供者 |
|---|---|---|
| `ui/state`（A） | `effective_hours`、`calc_capacity`（`refresh_capacities`） | B |
| `ui/availability`（A） | `effective_hours`、`CATEGORIES`、`parse_availability_with_ai` | B、D |
| `ui/assign`（A） | `assign_tasks` | B |
| `app.py`（A） | `effective_hours`、`calc_capacity`、`assign_tasks`（「試用範例」的專題進行中） | B |
| `ui/tasks`、`ai/tasks`、`ai/chat`（D） | `next_task_id`、`split_task`、`copy_task_for_all`、`merge_ai_tasks`、`CATEGORIES` | B |
| `ui/tasks`（D） | `update_tasks`、`capacities` | A |
| `ui/metrics`（C） | `capacities`；`update_tasks`（套用 AI 換人建議）；`chat_about_assignment` | A、D |
| `ui/metrics`（C）、`ui/tasks`（D） | `build_chat_context`（給 AI 對話的專題背景） | A |
| `ui/reassign`（A） | `effective_hours`、`calc_capacity`、`reassign_unfinished`；`calc_load_rates`、`calc_total_burden`、`estimate_bias`、`max_min_ratio`、`std_dev`、`gini`、`find_overload`；`explain_reassign_with_ai` | B、C、D |

### 15.5 Streamlit 實作注意事項

- **程式改寫輸入元件的值**：例如把 AI 解析出的每週小時填進 `number_input`。要在按鈕的 `on_click` 回呼函式裡改寫該元件 `key` 對應的 `session_state`；元件畫出後才改會出錯。
- **輸入元件的初值**：有 `key` 的輸入元件不要同時傳 `value=`，改成畫出元件前檢查，`session_state` 沒有這個 key 時才從共用資料帶入初值。同時傳 `value=` 時，key 被清掉後瀏覽器仍會送回舊的輸入，載入試用範例後畫面會停在舊資料。
- **可編輯表格**：`st.data_editor` 以 `session_state` 的資料為輸入，`key` 分頁 1 寫成 `"tasks_editor_" + str(tasks_version)`、分頁 3 寫成 `"assign_editor_" + str(tasks_version)`；回傳值與原資料不同時才呼叫 `update_tasks` 寫回。沒填完的列（名稱空白）不寫入，但不擋住其他列的修改。
- **表格欄位設定**：負責人與類型用 `st.column_config.SelectboxColumn`；截止日用 `DateColumn`（限專題期間）；由 `ui/` 的檔案負責姓名與組員 id 的轉換：畫面顯示姓名，寫回 `tasks` 時存 id；狀態顯示「未開始／進行中／已完成」；工時用 `NumberColumn`（0.5–20，間隔 0.5，可留空），工時改得和原本不同時由程式把 `est_source` 改成 `"manual"`；新增的列由程式用 `next_task_id` 補上 id 與預設欄位。
- **日期格式**：`date_input` 取得的日期，在 `ui/` 的檔案用 `.isoformat()` 轉成 `"YYYY-MM-DD"` 字串後才傳給邏輯函式；邏輯函式只接受字串。
- **渲染順序**：Streamlit 每次執行都會把三個分頁全部畫一次，順序是分頁 1 → 2 → 3。共用資料要在畫分頁前算好（`refresh_capacities`），不能由後面的分頁算給前面的分頁用，否則前面的分頁會讀到上一次的值。

---

## 16. 函式與工作分工

### 16.1 函式清單

型別寫法：`list[dict]` 代表「裡面放 dict 的 list」。

**A**

| 函式 | 檔案 | 輸入 | 輸出 |
|---|---|---|---|
| `load_json(path, default)` | logic/storage | 路徑 str、檔案不存在或損壞時的預設值 dict | dict；損壞的檔案先改名為 `.bak` 保留 |
| `save_json(path, data)` | logic/storage | 路徑 str、dict | 無 |
| `next_member_id(members)` | logic/members | `list[dict]` | 下一個組員 id str，例如 `"m3"` |
| `parse_member_names(text, existing_names)` | logic/members | 貼上的文字 str、現有姓名 list | 新姓名 list：以逗號、頓號、換行分隔，去除空白、重複與已存在的姓名 |
| `remove_member(members, tasks, member_id)` | logic/members | 組員 list、任務 list、組員 id | (新組員 list, 新任務 list)：該組員有已完成任務時改 `active` 為 false 並保留，否則移除；他負責的未完成任務改未指派並取消固定 |
| `normalize_data(project, members, tasks)` | logic/export | dict、list、list | (project, members, tasks)：補齊欄位並轉換舊格式（14） |
| `build_backup(project, members, tasks)` | logic/export | dict、list、list | 備份 JSON str（14） |
| `parse_backup(text)` | logic/export | 備份檔文字 str | (資料 dict 或 None, 錯誤訊息 str 或 None)；不是 FairSplit 備份時訊息為「這不是 FairSplit 的備份檔」；資料經 `normalize_data` |
| `format_summary(project, members, tasks, capacities, options)` | logic/export | dict、list、list、dict、選項 set | 純文字摘要 str，格式見案例 40 |
| `build_chat_context(project, members, tasks, capacities, today)` | logic/export | dict、list、list、可用工時 dict、今天日期 str | AI 對話的專題背景 str，內容見 5.3「AI 對話的共同規則」第 1 點（案例 47） |
| `format_week(start, deadline, today)` | logic/export | 日期 str ×3 | 週次 str，例如「第 2 週／共 4 週」「尚未開始（共 4 週）」「已過截止日」（4.7） |
| `is_in_progress(project, tasks, today)` | logic/export | dict、list、今天日期 str | bool：是否「專題進行中」（4.7） |
| `init_state()`、`show_notice()`、`render_sidebar()`、`save_all()` | app | 無 | 無（15.2、5.6、3.1） |
| `render_guide()` | ui/guide | 無 | bool：有顯示使用教學時回傳 True，由 `app.py` 存檔後停止畫出分頁（3.1） |
| `open_guide()` | ui/guide | 無 | 無：重新打開使用教學（側欄按鈕回呼） |
| `render_availability_tab()` | ui/availability | 無 | 無（分頁 2） |
| `update_tasks(new_tasks, undo_label=None)` | ui/state | 任務 list、復原標籤 str 或 None | 無：寫入 `tasks`、`tasks_version` 加 1；有 `undo_label` 時先把寫入前的 `tasks` 存進 `undo`，沒有時把 `undo` 設為 None（案例 44、48） |
| `undo_last()` | ui/state | 無 | 無：把 `undo` 的任務寫回並清空 `undo` |
| `refresh_capacities()` | ui/state | 無 | 無：依 `members`（先經 `effective_hours`）與 `project` 重算 `capacities`，有變動才寫入（15.2） |
| `render_assign_section()` | ui/assign | 無 | 無（分頁 3 上半） |
| `render_reassign_section()` | ui/reassign | 無 | 無（追進度，4.7） |

**B**

| 函式 | 檔案 | 輸入 | 輸出 |
|---|---|---|---|
| `effective_hours(members)` | logic/capacity | 組員 list | dict：組員 id → 有效每週時數（4.2）；常數 `DEFAULT_WEEKLY_HOURS = 6` |
| `count_available_days(start, deadline, unavailable)` | logic/capacity | 日期 str ×2、日期 list | int |
| `calc_capacity(member, start, deadline)` | logic/capacity | 組員 dict（`weekly_hours` 已是有效時數）、日期 str ×2 | float；起點取 `start` 與 `joined` 較晚者 |
| `sort_tasks(tasks)` | logic/planner | `list[dict]` | 依工時大到小、再依 id 數字部分由小到大排序的新 list |
| `pick_member(task, loads, capacities, skills)` | logic/planner | 任務 dict、目前工時 dict、可用工時 dict、擅長 dict（組員 id → 類型 list） | 組員 id str（4.3 第 4、5 步）；常數 `SKILL_TOLERANCE = 0.1` |
| `assign_tasks(tasks, capacities, skills=None, only_unassigned=False)` | logic/planner | `list[dict]`、可用工時 dict、擅長 dict、bool | dict（任務 id → 組員 id），見 4.3 |
| `reassign_unfinished(tasks, members, start, today, deadline)` | logic/planner | `list[dict]`、補好有效時數的組員 list、日期 str ×3 | dict：只含要換人或新指派的任務（4.7） |
| `topo_order(tasks)` | logic/planner | 含 `depends_on` 的 `list[dict]` | (順序 list, 錯誤訊息 str 或 None) |
| `CATEGORIES` | logic/task_ops | — | 類型清單（3.1） |
| `next_task_id(tasks)` | logic/task_ops | `list[dict]` | 下一個任務 id str，例如 `"T3"` |
| `split_task(tasks, task_id, parts=2)` | logic/task_ops | `list[dict]`、任務 id、份數 int | 依 4.6 拆分後的新 `list[dict]`；無法拆分時回傳原 list |
| `copy_task_for_all(tasks, task_id, member_ids)` | logic/task_ops | `list[dict]`、任務 id、組員 id list | 依 4.6 全員參與後的新 `list[dict]` |
| `merge_ai_tasks(existing, ai_tasks, mode="replace")` | logic/task_ops | 現有任務 list、AI 合法任務 list、`"replace"` 或 `"add"` | 新 `list[dict]`：`"replace"` 保留固定或已完成的任務、刪除其他現有任務；`"add"` 保留全部現有任務；AI 任務依 5.4 補欄位（含 `category`），id 依完整的現有任務計算 |

**C**

| 函式 | 檔案 | 輸入 | 輸出 |
|---|---|---|---|
| `calc_load_rates(tasks, capacities)` | logic/fairness | `list[dict]`、可用工時 dict | dict（組員 id → 負載率，依 4.1；工時 null 的任務不計） |
| `format_load_formula(w, c)` | logic/fairness | float、float | 算式 str（4.4）；`c` 為 0 時回傳「無可用工時」 |
| `max_min_ratio(rates)`、`std_dev(rates)`、`gini(rates)` | logic/fairness | 負載率 dict | float（最大最小比可為 None） |
| `find_overload(rates)` | logic/fairness | 負載率 dict | 超載組員 id list |
| `calc_progress(tasks)` | logic/fairness | `list[dict]` | (每人完成率 dict, 全組完成率)，依 4.5 |
| `estimate_bias(tasks)` | logic/fairness | `list[dict]` | dict（第 6 節第 3 項） |
| `calc_work_share(tasks)` | logic/fairness | `list[dict]` | dict：組員 id → 工作量佔比（4.4） |
| `calc_time_share(capacities)` | logic/fairness | 可用工時 dict | dict：組員 id → 時間佔比（4.4） |
| `calc_total_burden(tasks)` | logic/fairness | `list[dict]` | dict：組員 id → 總負擔小時（4.7） |
| `summarize_fairness(rates, overload, names)` | logic/fairness | 負載率 dict、超載 id list、組員 id → 姓名 dict（依名單順序） | 白話總結 str（4.4） |
| `render_metrics_section()` | ui/metrics | 無 | 無（分頁 3 下半） |

**D**

| 函式 | 檔案 | 輸入 | 輸出 |
|---|---|---|---|
| `validate_availability(data, start, deadline)` | logic/validators | AI 回傳的 dict、日期 str ×2 | (清理後的 dict, 提示訊息 list)，依 5.4 |
| `call_ai(prompt, images=None, timeout=15)` | ai/client | 提示詞 str、圖片 list（每項為 `(mime 類型 str, bytes)`）、逾時秒數 | (AI 回傳的文字 str 或 None, 錯誤種類 str 或 None)；錯誤種類見 5.4（案例 49） |
| `parse_ai_json(text)` | ai/client | AI 回傳文字 | 解析後的 dict 或 list；無法解析回傳 `None`（5.4） |
| `build_task_prompt(description, deadline, member_count, weeks, skill_counts, existing_titles, attachment_text, mode)` | ai/tasks | str、日期 str、int、int、dict、list、str、`"replace"` 或 `"add"` | 提示詞 str（5.3） |
| `normalize_task(task)` | ai/tasks | 單一任務 dict | (清理後的任務 dict 或 None, 訊息 str)（5.4） |
| `split_tasks_with_ai(description, deadline, member_count, weeks, skill_counts, existing_titles, attachment_text, images, mode)` | ai/tasks | 同 `build_task_prompt`，加上圖片 list | `(list[dict], list[str])`：(含 `title`、`est_hours`、`category` 的合法任務, 提示訊息)（5.4） |
| `estimate_hours_with_ai(description, titles)` | ai/tasks | str、任務名稱 list | (dict：名稱 → 工時, 提示訊息 list) |
| `explain_reassign_with_ai(before, after, metrics, names)` | ai/tasks | 重排前後 dict、指標 dict、組員 id → 姓名 dict | 白話說明 str；失敗回傳空字串 |
| `build_availability_prompt(text, start, deadline)` | ai/availability | str、日期 str ×2 | 提示詞 str（5.3） |
| `parse_availability_with_ai(text, start, deadline)` | ai/availability | 描述 str、日期 str ×2 | `(dict 或 None, list[str])`：AI 沒有回應或看不懂時 dict 為 `None`；每週小時無法判斷時 `weekly_hours` 為 `None` 並保留合法日期；這兩種情況的訊息都含「請手動填寫每週可用小時」 |
| `extract_text(filename, data)` | ai/files | 檔名 str、bytes | (文字 str, 訊息 str 或 None)：txt 以 UTF-8 解碼（失敗再試 cp950）、pdf 用 `pypdf`、pptx 用 `python-pptx`；圖片回傳空字串；讀不到文字時訊息為「{檔名} 讀不到文字」 |
| `chat_about_tasks(history, context, tasks, message, attachment_text="")` | ai/chat | 對話紀錄 list（`{"role", "content"}`）、專題背景 str、任務 list、str、附件文字 str | (回覆 str, 新任務 list 或 None)；只送最近 `MAX_CHAT_ROUNDS` 輪（5.3）；新任務經 `normalize_task`，再依 5.3「任務對話」的規則用 id 對應成完整任務 dict；固定的任務若被改動或刪除，以原任務放回；失敗回傳 ("AI 暫時無法回答", None)（案例 46） |
| `chat_about_assignment(history, context, message, tasks, members)` | ai/chat | 對話紀錄 list、專題背景 str、str、任務 list、組員 list | (回覆 str, 換人建議 dict：任務 id → 組員 id)：任務用 id 對應、組員用 `name` 對應；對不到、任務已完成、組員 `active` 為 false、或負責人沒變的建議都略過；只送最近 `MAX_CHAT_ROUNDS` 輪；失敗回傳 ("AI 暫時無法回答", {})（案例 45） |
| `render_tasks_tab()` | ui/tasks | 無 | 無（分頁 1） |

`parse_availability_with_ai` 回傳前呼叫 `validate_availability`。

函式名稱、參數順序與回傳型別以本表為準；要改函式表、第 14 節資料格式或 15.2 共用 key，向 A 提出，由 A 決定並更新 spec、通知受影響的組員。

### 16.2 每人負責範圍

| 組員 | 程式 | 驗收案例 | 其他工作 | 簡報頁 |
|---|---|---|---|---|
| A 林其棣 | 主程式與側欄、使用教學、資料讀寫、讀檔相容與備份、純文字摘要、組員函式、共用狀態寫入與復原、告知彈窗、自動存檔、分頁 2、分頁 3 上半、追進度 | 6、12、13、14、38、39、40、44、47、48 | 規格與介面決定、整合、README、Demo 影片錄製、訪談 2 位 | 封面、問題與需求、解決方案（畫面） |
| B 董謙耀 | 有效時數與可用工時、排序與分配（含擅長規則）、最少變動重排、任務 id、拆分與協作、合併 AI 任務 | 1–4（分配部分）、7、9、15、18、19、20、21、24–34 | `run_tests.py`、`data/demo/` 範例資料、訪談 2 位 | 解決方案（流程、貪心法） |
| C 鄭勤翰 | 公平指標、算式、完成率、偏差、佔比、總負擔、白話總結、分頁 3 下半 | 1–4（指標部分）、17、22、23、35–37 | 訪談彙整（寫入 `docs/interviews.md`）、試用與 7.2 判準紀錄（寫入 `docs/trials.md`）、訪談 2 位 | 與現有做法比較、影響力 |
| D 黃政捷 | AI 呼叫與解析、AI 拆任務與估工時、檔案取文字、AI 對話、AI 解析與驗證可用時間、重排說明、分頁 1 | 5、8、10、11、41、42、43、45、46、49 | AI 供應商實測；A 的備援：A 兩天內未回應時，代行整合與介面判斷，事後告知 A；訪談 2 位 | AI 應用與人機協作 |

---

## 17. 驗收案例

預期結果皆已手算，小數比對容許誤差 0.01。案例中的 m1、m2 是測試資料的組員 id，不是本組組員代號。各案例的負責人見 16.2；測試寫在 `tests/test_<代號>.py`，用 `if` 比對預期值並印出「通過／失敗」，`python run_tests.py` 一次執行全部。AI 相關案例用事先存好的 AI 回應字串測試，不實際呼叫 AI；案例 12、13 的畫面部分以手動操作檢查。

案例 16（姓名遮蔽）已隨去識別化一起刪除，編號保留不重用。除非另外說明，案例中的任務沒有類型（`category` 為 null）、組員沒有擅長項目。

| 案例 | 設定 | 預期結果 |
|---|---|---|
| 1 均等 | m1、m2 可用工時皆 10；任務 5、3、2 | 5 → m1（並列，依 id）；3 → m2；2 → m2。m1 5h、m2 5h；負載率 0.5／0.5；最大最小比 1.0；標準差 0；Gini 0 |
| 2 不均等 | m1 可用 10、m2 可用 5；任務 6、3、1 | 6 → m1（0.6 < 1.2）；3 → m2（0.6 < 0.9）；1 → m1（0.7 < 0.8）。m1 7h（0.7）、m2 3h（0.6）；最大最小比 ≈ 1.17；標準差 0.05；Gini ≈ 0.04 |
| 3 零可用 | m1 可用 10、m2 可用 0；任務 4、2 | 全分給 m1（0.6）；m2 顯示「未參與」；不發生除以 0；最大最小比 1.0 |
| 4 超載 | m1、m2 可用工時皆 5；任務 8、4 | 8 → m1（1.6）；4 → m2（0.8）；m1 標「超過可用時間」；程式不當機 |
| 5 AI 沒有回應 | `call_ai` 回傳 (None, "error") | `split_tasks_with_ai` 回傳 `([], ["AI 沒有回應，請手動新增任務或稍後再試"])`；手動表單可用 |
| 6 中文檔案 | 含中文任務名稱的資料用 `save_json` 寫入，再用 `load_json` 讀回 | 內容一字不差，沒有 `UnicodeDecodeError` |
| 7 可用工時 | 2026-11-23 至 2026-12-18、每週 8 小時、請假 2026-12-01 | 可用天數 25；可用工時 ≈ 28.6 |
| 8 AI 任務部分看不懂 | AI 回傳 3 個任務，其中 1 個 `est_hours` 為 -2 | 保留 2 個合法任務，提示「AI 回應有 1 個任務看不懂，已略過」 |
| 9 固定任務 | m1、m2 可用工時皆 10；T1（5h）指定給 m2 並固定；另有 T2（4h）、T3（2h） | T1 仍屬 m2；T2 → m1（0.4 < 0.9）；T3 → m1（0.6 < 0.7）。m1 6h（0.6）、m2 5h（0.5） |
| 10 AI 解析可用時間 | 期間 2026-11-23 至 2026-12-18；AI 回傳 `{"weekly_hours": 6, "unavailable_dates": ["2026-12-01", "2027-01-05"]}` | 每週 6 小時；保留 2026-12-01；2027-01-05 在期間外被丟棄並提示 |
| 11 AI 解析失敗 | AI 回傳非 JSON，或 `weekly_hours` 為 null | 欄位留空，顯示「請手動填寫每週可用小時」；`weekly_hours` 為 null 時，回應中合法的請假日期照樣保留 |
| 12 資料使用告知 | 刪除 `settings.json` 後啟動 | 跳出告知彈窗；按「同意並開始」後重開不再出現；按「不使用 AI」後 AI 按鈕全部停用；從側欄重開彈窗改選「同意並開始」後 AI 按鈕恢復；`settings.json` 的 `notice_version` 為 1 時啟動也會跳出彈窗，選擇後寫入 2 |
| 13 自動存檔 | 新增一個任務後重新整理頁面 | 任務仍在；`data/tasks.json` 內容與畫面一致 |
| 14 刪除組員 | m2 負責 T1（未完成、固定）與 T3（已完成）；m3 沒有任何任務；刪除 m2、再刪除 m3 | m2 仍在名單但 `active` 為 false；T1 的 `assignee` 變 null、`locked` 變 false；T3 仍屬 m2；m3 從名單移除 |
| 15 重新拆任務 | 已有 T1（固定）、T2（未固定）；AI 回傳 2 個合法任務；`mode="replace"` | T1 保留；T2 刪除；新任務 id 為 T3、T4 |
| 17 完成率 | m1 負責 T1（5h，已完成）、T2（3h，未開始）；m2 負責 T3（2h，進行中） | m1 完成率 0.625；m2 完成率 0；全組完成率 0.5 |
| 18 已完成任務不重分 | m1、m2 可用工時皆 10；T1（5h）指派給 m2、已完成、未固定；另有 T2（4h）、T3（2h） | T1 仍屬 m2；T2 → m1（0.4 < 0.9）；T3 → m1（0.6 < 0.7） |
| 19 拆成兩份 | T1「寫報告」5h，指派 m1 並固定；另有 T2；`split_task(tasks, "T1")` | T1「寫報告（1/2）」2.5h，仍屬 m1 且固定；新增 T3「寫報告（2/2）」2.5h，未指派、未固定；兩者 `group` 為 "T1"；工時 0.5 的任務無法拆分 |
| 20 擅長採用 | m1、m2 可用工時皆 10；m2 擅長「簡報製作」；T1（4h，簡報製作）；T2（3h，無類型） | T1：最低為 m1（0.4，並列依 id），擅長者 m2 為 0.4 ≤ 0.5，分給 m2；T2 → m1（0.3 < 0.7）。m1 3h、m2 4h |
| 21 擅長不採用 | m1 可用 10、m2 可用 5；m2 擅長「程式開發」；T1（8h，程式開發） | m1 為 0.8、m2 為 1.6；1.6 > 0.9，分給 m1 |
| 22 負載率算式 | `format_load_formula(12, 15)`；`format_load_formula(0, 0)` | 前者回傳「負載率 = 已分配工時 ÷ 可用工時 = 12 ÷ 15 = 0.80」；後者回傳「無可用工時」 |
| 23 實際工時偏差 | T1：m1、估 4、實際 5、已完成；T2：m1、估 2、實際 3、已完成；T3：m2、估 3、實際 3、已完成；T4：m2、估 2、實際 null、已完成；T5：m1、估 2、實際 4、進行中；T6：未指派、估 1、實際 2、已完成 | m1 =（1.25 + 1.5）÷ 2 = 1.375；m2 = 1.0；結果只有 m1、m2；`estimate_bias([])` 回傳 {} |
| 24 有效時數 | (a) m1 8、m2 4、m3 null（皆 active）；(b) m1 6、m2 null、m3 4 但 `active` 為 false；(c) m1、m2 都是 null | (a) m3 = 6；(b) m2 = 6、m3 = 0；(c) m1、m2 = 6（預設） |
| 25 加入日期 | 期間 2026-11-30 至 2026-12-13（14 天）；每週 7 小時；(a) `joined` 2026-12-07；(b) `joined` 2026-11-01；(c) `joined` null | (a) 7 天 → 7.0；(b) 14.0；(c) 14.0 |
| 26 擅長者多人取最低 | m1、m2、m3 可用工時皆 10；m2、m3 擅長「簡報製作」；T1（2h，簡報製作）固定給 m2；T2（3h，簡報製作） | T2：全體最低為 m1（0.3，與 m3 並列依 id）；擅長者中 m3 為 0.3（m2 為 0.5）；0.3 ≤ 0.4，分給 m3 |
| 27 只分配未指派 | m1、m2 可用工時皆 10；T1（5h）已指派 m2、未固定；T2（4h）未指派 | `only_unassigned=True`：T1 → m2、T2 → m1（0.4 < 0.9）；`only_unassigned=False`：T1 → m1（並列依 id）、T2 → m2 |
| 28 待估任務 | m1 可用 10；T1（null）；T2（3h） | `assign_tasks` 回傳 {"T2": "m1"}；T1 不在結果內；`calc_load_rates` 為 m1 0.3 |
| 29 拆給三人 | T1「訪談」6h 指派 m1；`split_task(tasks, "T1", 3)` | T1「訪談（1/3）」2h 仍屬 m1；T2「訪談（2/3）」2h、T3「訪談（3/3）」2h 未指派；`group` 皆為 "T1"；5h 拆三份為 2、1.5、1.5 |
| 30 全員參與 | T1「上台排練」1h；`copy_task_for_all(tasks, "T1", ["m1", "m2"])` | T1「上台排練（全員）」1h 指派 m1 並固定；新增 T2「上台排練（全員）」1h 指派 m2 並固定；`group` 皆為 "T1" |
| 31 補充模式合併 | 現有 T1（未固定、未開始）；AI 回傳 2 個合法任務；`mode="add"` | T1 保留；新增 T2、T3，`est_source` 為 "ai" |
| 32 最少變動重排 | 期間 2026-11-23 至 2026-12-13；今天 2026-11-30；m1、m2、m3 每週 7 小時（剩下 14 天 → R 皆 14；整段 21 天 → C 皆 21）；T1：m1、已完成、估 4、實際 6；T2：m1、未開始 10h；T3：m1、未開始 6h；T4：m2、進行中 8h；T5：m3、未開始 4h；T6：m2、未開始 2h | m1 剩下 16h > 14，超出 2；工時 ≥ 2 的最小任務是 T3（6h）；m2 加上後 16 > 14 不行；m3 加上後 10 ≤ 14，交給 m3。回傳 {"T3": "m3"}；T4 進行中不動 |
| 33 重排無法改善 | 期間與今天同案例 32；m1、m2 每週 7 小時；T1：m1、未開始 20h；T2：m2、未開始 14h | m1 超出 6，只有 T1 可移；m2 加上後 34 > 14 不行；回傳 {} |
| 34 重排指派未指派任務 | 期間與今天同案例 32；m1、m2 每週 7 小時；T1：m1、未開始 4h；T2：未指派、未開始 3h | 沒有人超出；T2 交給總負擔率較低的 m2（3 ÷ 21 < 7 ÷ 21）；回傳 {"T2": "m2"} |
| 35 總負擔 | 案例 32 的任務 | `calc_total_burden`：m1 22（6 + 10 + 6）、m2 10、m3 4 |
| 36 佔比 | T1 6h 給 m1、T2 4h 給 m2、T3 2h 未指派；capacities m1 30、m2 10、m3 0 | 工作量佔比 m1 0.6、m2 0.4；時間佔比 m1 0.75、m2 0.25（m3 不列入） |
| 37 白話總結 | names {m1: 小明, m2: 小華}；(a) rates {m1: 0.25, m2: 0.22}、無超載；(b) rates {m1: 1.2, m2: 0.5}、超載 [m1]；(c) rates {m1: 0.9, m2: 0.3}；(d) rates {} | (a)「分工平均：每人負載率在 0.22–0.25 之間，沒有人超過可用時間」；(b)「小明的工作超過可用時間」；(c)「分工有落差：負載率從 0.30 到 0.90，可以考慮調整」；(d)「還沒有分配結果」 |
| 38 備份還原 | 任意 project、members、tasks；`parse_backup(build_backup(...))`；`parse_backup("不是 JSON")` | 前者還原內容一字不差、錯誤訊息為 None；後者回傳 (None, "這不是 FairSplit 的備份檔") |
| 39 讀檔相容 | project 有 `project_type`；組員只有 `id`、`name`、`weekly_hours: 0`；任務只有 `id`、`title`、`est_hours`、`preferred` | `project_type` 被刪；組員 `weekly_hours` 為 null、`active` true、`skills` []、`joined` null、`unavailable_dates` []；任務沒有 `preferred`，其他欄位為預設值 |
| 40 純文字摘要 | 專題「期末報告」、截止 2026-12-18；小明負責「寫報告」3h（截止 12/10，已完成）與「做簡報」2h；小華負責「查資料」4h；「測試」1h 未指派 | 不勾選：「期末報告｜分工（截止 12/18）\n小明：寫報告、做簡報\n小華：查資料\n未指派：測試」；勾選「預計工時」「截止日」「目前進度」：「小明：寫報告（3 小時，12/10 前，已完成）、做簡報（2 小時）」；勾選「每人合計工時」時每人一行最後加「　共 5 小時」；任務依截止日排序，沒有截止日的排最後；「目前進度」只標「已完成」「進行中」；勾選「可用時數與負載率」時每人一行最後加「　可用 24 小時，負載率 0.21」；沒有任務的組員寫「（目前沒有任務）」，不再參與且沒有任務的組員不列出；「全員參與」的任務（同一 `group` 且名稱都以「（全員）」結尾）不列在個人那一行，改在最後加一行「全員：上台排練」，但仍計入每人合計工時；「拆給幾人」的各份照常列在各自負責人那一行 |
| 41 寬鬆解析任務 | `normalize_task`：(a) `{"title": " 寫報告 ", "est_hours": "3"}`；(b) `{"title": "寫報告", "hours": 2.25}`；(c) 名稱 31 字；(d) `est_hours` 0；(e) `est_hours` 25；`split_tasks_with_ai` 收到「好的！{"tasks": [...]}」與頂層 list | (a) 寫報告、3.0；(b) 2.5；(c) 截為 30 字；(d) None；(e) 20；兩種回應都能解析 |
| 42 寬鬆解析可用時間 | 期間 2026-11-30 至 2026-12-28；AI 回傳 `{"weekly_hours": "6小時", "unavailable_dates": ["12/08", "2026-12-08"]}`；另一個回傳 `weekly_hours` 100 | 前者每週 6、日期 ["2026-12-08"]（去重）；後者每週 60 並提示 |
| 43 檔案取文字 | `extract_text("a.txt", "第一週交題目".encode("utf-8"))`；`extract_text("b.png", ...)` | 前者回傳 ("第一週交題目", None)；後者回傳 ("", None) |
| 44 復原 | `update_tasks(new_tasks, undo_label="分配")` 後呼叫 `undo_last()` | `tasks` 回到寫入前；`undo` 為 None；`tasks_version` 每次寫入都加 1 |
| 45 分工意見的換人建議 | 任務 T1「寫報告」m1 未開始、T2「做簡報」m1 已完成、T3「查資料」m2 進行中；組員 m1 小明、m2 小華（皆參與）、m3 小美（`active` false）；AI 回傳 `{"reply": "建議調整", "changes": [{"task": "T1", "to": "小華"}, {"task": "T2", "to": "小華"}, {"task": "T3", "to": "小美"}, {"task": "T9", "to": "小明"}, {"task": "T3", "to": "小華"}]}`；另一次回傳非 JSON | 前者回傳 ("建議調整", {"T1": "m2"})；後者回傳 ("AI 暫時無法回答", {}) |
| 46 對話只送最近 10 輪 | 對話紀錄有 12 輪（24 筆，第 n 輪組長說「第 n 題」）；`chat_about_tasks` 送出時用假的 `call_ai` 記下提示詞；T1 固定、T2 指派給 m1；AI 回傳 `[{"id": "T2", "title": "查資料", "est_hours": 5}, {"id": null, "title": "做海報", "est_hours": 2}]` | 提示詞含專題背景、「第 3 題」到「第 12 題」與這次的訊息，不含「第 1 題」「第 2 題」（用「第 1 題」而不是「問題 1」，因為「問題 1」也出現在「問題 10」裡）；回傳的新任務中 T1 原樣放回；T2 仍指派給 m1、工時改為 5；「做海報」的 id 為 T3 |
| 47 對話的專題背景 | 專題「期末報告」2026-11-30 至 2026-12-28、今天 2026-12-07；小明每週 6 小時、擅長簡報製作；小華沒填（以 6 小時估算）；任務「寫報告」4h 給小明、固定、進行中；「查資料」待估、未指派 | 回傳的文字含「期末報告」「第 2 週」「小明」「6」「簡報製作」「小華」「以 6 小時估算」「T1」「寫報告」「固定」「進行中」「T2」「查資料」「待估」「尚未指派」 |
| 48 手動修改清掉復原 | `update_tasks(A, undo_label="分配")` 後再 `update_tasks(B)`（沒有標籤），再呼叫 `undo_last()` | 第二次寫入後 `undo` 為 None；`undo_last()` 不做事，`tasks` 仍是 B |
| 49 AI 錯誤種類 | 假的 OpenAI 用戶端分別丟出 429 錯誤、逾時錯誤、一般錯誤；`.env` 三個值缺一個 | `call_ai` 依序回傳 (None, "quota")、(None, "timeout")、(None, "error")、(None, "no_key")；`split_tasks_with_ai` 收到 "quota" 時訊息為「AI 免費額度暫時用完，請過一分鐘再試，或改用手動輸入」；`no_key` 時不呼叫外部服務 |
