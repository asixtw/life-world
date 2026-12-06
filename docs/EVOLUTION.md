# Life World｜App 與原型功能演進

- 2026-11-29 分工變更由 Boyi 指示。團隊目前只有 Boyi，由 Boyi 負責產品決策與核准，Life World PM 負責規劃、Codex 實作、測試與交付。Jerry 與歐桑的原分工已於 2026-11-29 停用。

## 2026-12-06 Alpha 每日業務寫入額度

候選工作樹將個人與全站寫入額度改為按台北日曆日重新計次，預設分別為 500 與 20000。相符收據重送可沿用結果，失敗交易的計次一起回滾。每日桶沿用既有資料列，以台北午夜轉 UTC 作為日期標記。標記不符的桶在首次成功寫入時原地歸 1，涵蓋當天白天建立的舊桶。shared 全站來源閘維持每小時滾動，預設取 3000 與每日全站上限的較小值。全站與個人用不同 HTTP 409 錯誤碼與文案。候選尚未部署。[候選配置](../deploy/README.alpha-candidate.md#業務寫入每日額度) · [本機驗收](ACCEPTANCE.md#2026-12-06-alpha-每日業務寫入額度)

## 2026-12-06 目標重複規則

1206f 候選重開「調整未來安排」時，依保存的每週規則還原星期、快捷與今天起的單日例外。直接保存與延長期間保留已存日期，每月子規則沿用已存日期顯示。API 與資料表沿用現有欄位。[候選驗收](ACCEPTANCE.md#2026-12-06-lwp-26-1206f)

1206e 候選在共用編輯器統一「每天」「平日」的摘要與快捷選取狀態。訪客首次設定展開習慣時自動定位，手機增加行動列上方的可捲動空間。新增 `test` 模式的隔離帳密旅程，涵蓋已註冊帳號由六步精靈保存手動排除日期，以及「調整未來安排」的跨月回讀。沿用現有 API 欄位與資料表。[候選驗收](ACCEPTANCE.md#2026-12-06-lwp-26-1206e)

LWP-26 候選在首次設定第三步以三列摘要呈現習慣名稱、節奏與天數，全部預設收合。點開一列即可使用與六步目標建立精靈及「調整未來安排」共用的重複規則編輯器。標題保留每日或週一、三、五的預設節奏，手機底部固定「就這樣開始」及「上一步」。旗標關閉時，首次設定仍以「調整天數」展開舊曆。[候選驗收](ACCEPTANCE.md#2026-12-06-lwp-26-首次設定版面修正)

首次設定與目標排程編輯共用分頁加摘要，支援每週、每月固定日期及第 N 個週幾。重開或延長保留已存日期，替換既有日期的星期快選與清除安排提供確認。旗標預設只對指定測試帳號開放。可在月曆加減單日，保存時展開為既有日期清單。休息日目前有共用元件模式，入口待接。已實作於分支 feat/repeat-rule，待 Boyi 驗收。[重複規則規格](REPEAT_RULE_SPEC.md)

## 2026-12-01 PR #30 四首情境底樂

導覽與孵化、日常世界、記錄及關係回顧各有一首 ACE-Step 1.5 循環底樂。進入目標詳情時依當頁正式狀態選曲，錄音授權期間淡出並在錄音開始前釋放音樂音源。素材與接入規格見[四首 AI 情境底樂 v1](art/AI_BGM_V1.md)。

## 2026-11-30 PR #30 照片上傳與私人筆記 P0

目標佐證與經歷照片共用裝置端 JPEG 壓縮，沿用瀏覽器解碼的 EXIF 方向。目標頁在處理與上傳時鎖定按鈕並顯示進度，成功即顯示可回讀的佐證，失敗可用同一張原圖重試。Public Alpha 的佐證請求改套用有界的 multipart 傳輸護欄。

私人筆記加入三個固定寫作開頭、行內編輯與二次確認刪除。紀錄與人物卡共用畫面，舊筆記與人物設定仍依既有回執辨識。編輯與刪除僅限本人私人筆記，刪除與來源關聯清理一併提交。這次沿用原資料表，發布條件與本機驗收見[驗收紀錄](ACCEPTANCE.md#2026-11-30-pr-30-照片上傳與私人筆記-p0)。

## 2026-11-30 PR #30 私人筆記整併

紀錄次要連結、帳號選單及關係人物卡共用私人筆記。正文即可保存，人物卡帶入關聯並篩選清單。舊網址與筆記資料沿用既有人物權限及設定回執。真人模擬路由預設關閉，先於來源與模型流程回傳 `503 person_simulation_disabled`。本機交付見[私人筆記整併](ux/HERITAGE_RESTORE_PR30.md#私人筆記整併)。

## 2026-11-30 PR #30 獨立誕生主舞台

第一個目標建立後進入 `#birth`，全視窗呈現三次輕觸、蛋殼變化、柔和音效與 Lumi 揭曉。此瀏覽器可重整接續裂痕或揭曉畫面，按「走進我的世界」才回到日常首頁與快速確認。本機實作詳見[獨立誕生主畫面](ux/HERITAGE_RESTORE_PR30.md#獨立誕生主畫面)。

## 2026-11-29 PR #30 世界互動還原

第一顆目標蛋在世界頁及獨立孵化頁恢復三次輕觸，逐步顯示 3D 裂痕、播放三段音效，完成後才揭曉 Lumi。同一瀏覽器重整時可接續未完成階段。世界頁恢復問候、房間裝飾和待辦，主導覽回到世界／目標／紀錄／關係。訪客和登入流程會先在按鈕上顯示等待狀態，登出即回歡迎頁，正式撤銷在背景處理。版本差異與請求數見[PR #30 心血還原](ux/HERITAGE_RESTORE_PR30.md)。

## 2026-11-29 MLP P0 3D 房間與聲音

「今天」以寬幅房間呈現目標蛋與 Lumi，首筆正式紀錄完成前顯示一行操作提示。手機從「⋯」開啟使用指南，桌面入口設在「關於」。音訊採用 design-v1 素材，配樂在場景切換與循環接縫淡化，音樂與音效沿用獨立的本機偏好。

## 2026-11-29 MLP P0 首次體驗微調

訪客保存提示收合完整風險說明。首頁置中放大目標蛋，孵化時顯示 Lumi 自介，之後回到單句狀態文案。正式頁面移除英文小標，紀錄頁依目前帳號的本機待清理佇列顯示重試按鈕。

## 2026-11-29 MLP P0 今天、快速確認與慶祝

「今天」顯示連續紀錄、凍結、Lumi 與已採計習慣，補記可帶入當地日期。快速確認沿用草稿及人工確認交易，與完整流程共用一次性慶祝層。

直接開啟「今天」時，若已確認登入且 Lumi 已孵化，世界快照暫時讀取失敗仍會顯示 Lumi 與「重新讀取」。重新讀取成功後恢復習慣清單，身分與權限錯誤沿用既有處理。

## 2026-11-29 MLP P0 首次使用與主導覽

訪客略過自介，以三步設定目標與每日習慣，回到「今天」點一下孵化 Lumi。主導覽改為「今天／目標／紀錄」，保留人物路由及舊目標精靈。

## 2026-11-29 MLP P0 每日連續紀錄與 Lumi

`GET /api/state` 依使用者時區及已確認的正式經歷回傳 `streak`（含凍結及可補回日期）與 `lumi.mood`／`lumi.message`。

## 2026-11-11 PR26整合候選（未部署）

延續多人交易、AI可配置有限預算與本人用量隔離，加入DraftReview摘要/任務及逐人四維候選保存契約；跨Session、Owner隔離、來源失效與回滾已在本機SQLite/PG18驗證。核對頁可保存後重新整理讀回，來源未核對不因保存而解除；第四步四維候選可逐人採用/排除、選證據類型、查看原有事實與來源，最終同Confirm交易保存。第三步已能逐人加入四維候選並保存/核對；僅提及者明確事實來源不再誤當無關，但不增加互動。人物選擇區已改精簡卡片/明確角色與精確來源，保留舊同人多角色與Owner隔離；整體UX仍未核准。草稿AI後端另加入Provider/範圍綁定的可撤回同意，未授權不預留/傳送；缺欄位權限停用，單一手動/AI選擇、首次告知、同意重用/撤回與失敗保留UI已在本機接上；新版候選綁定草稿revision/hash，避免錯套其他版本。四步舊套件已依現行卡片/導覽更新，並補320px AI單選版面檢查；生日/任職候選已納入同一伺服器草稿JSON、跨Session與同交易Confirm；保留未完成資料、部分PATCH語意及來源/Owner/版本防護。人物基本資料候選UI已完成本機PG閉環：逐人補充、重登草稿、差異核對、同交易確認與詳情讀回；停止功能擴充，轉Integration QA。Owner UX核准、正式Schema/發布Gate未完成。完整結果與限制見[整合報告](integration/2026-11-11/INTEGRATION_RELEASE_REPORT.md)，不將本機PASS視為Alpha已套用。

## 2026-11-07 GCP-144 三階段孵化候選

加入三次明確輸入、防連點及reduced-motion的前端孵化呈現，沿用既有CSS Lumi；25筆候選PNG inventory保留來源與alpha/SHA。4項隔離Chromium測試通過；未部署，未替換正式角色。詳見[美術接入候選](art/README.md)。

## 2026-11-05 首次 CI/CD 失敗最小修復

Web／API 發布步驟改用官方 google-cloud-cli:slim 與映像自帶 Python 的絕對路徑；一次獨立容器檢查已證實兩者可執行。API 建置契約改驗證 Test→Build→Container Verification→明確 Push→release.py，禁止恢復 images 後置推送，保留公開存取／SQL／hostfix 安全限制。僅 API 契約 3 項及 YAML 基本檢查，發布器主要邏輯、IAM、資料庫、流量不改；正式重新部署須經本次 PR Merge 授權。

## 2026-11-05 CI/CD 等鎖與事故復原補充（續 e368379）

等鎖由 180 秒延長為 900 秒、輪詢 5 秒，保留 etag、新舊版本護欄及執行中 Build 不可接管；Web 總 timeout 改為 2700 秒。補入以 Build 終止狀態、Cloud Run 收斂、journal／實際流量及新 etag 為前提的最小事故復原程序，禁止覆蓋其他操作者流量。9 項相關檢查及本輪雙 preflight 通過；兩項 IAM 有效權限受組織可見權限限制尚未完整確認，不補 IAM、不改正式流量、不 Push／Merge。

## 2026-11-05 自動 CI/CD（工程交付，未推送 main）

Web／API 共用 `deploy/release.py`：固定 digest 的 0% 候選、IAM 健康檢查、指定 revision 發布、etag 發布鎖、防舊建置覆蓋與失敗回滾；保留 API 正式設定／hostfix 隔離及既有合成測試。不修改 App／DB schema，不執行資料庫 migration；本機 31 項部署檢查與唯讀 API 設定預檢通過，不代表已完成雲端發布。詳見兩份現行部署 README。

建立／最後更新：2026-11-03（Asia/Taipei）。維護原則見[共同研發指引](PRODUCT_GUIDE.md)。這是功能演進的完整紀錄入口；[ROADMAP](ROADMAP.md)保存後續工作，驗收證據仍保留於原文件。

## 版本與證據如何閱讀

| 類別 | 目前版本／狀態 | 意義 |
|---|---|---|
| 可執行 App | v0.3.0，本機 MVP | 以 [pyproject.toml](../pyproject.toml)與 [App 入口](../app/main.py)為據；未代表正式雲端部署 |
| Connections 設計原型 | v0.3，獨立前端示範 | 保留原貌作設計參考，與 App 編號各自管理 |
| Connections 正式整合 | v0.3.0 已完成 | 交會取代星圖，正式資料、來源與配對保存於 SQLite；見[完整驗收](CONNECTIONS_ACCEPTANCE.md) |

App 與原型各自編號。v0.1／v0.2 下方保留歷史結果；v0.3.0 的 100／14 是本輪實際執行，不混用先前測試。

## App 演進

### 環境修正｜Windows 可直接安裝鎖定依賴

- 日期：2026-10-30。`greenlet` 3.2.5 沒有 Windows 預編譯檔，使 `scripts/setup.py` 在沒有 C++ 編譯器的 Windows 失敗；`requirements.lock` 改為 Windows 鎖 3.2.4，其他平台維持 3.2.5，並補鎖 Windows 專用的 `colorama`。
- `scripts/setup.py` 現在讓環境與鎖定檔一致：基礎 Python 被移除時重建 `.venv`，移除鎖定外的套件，並提供 `--check` 比對實際安裝內容。損壞判定只看檔案結構，暫時性錯誤不會清除環境。新增 `tests/test_dependency_lock.py`、`tests/test_setup_script.py`。App 功能、資料與 API 未變，仍為 v0.3.0；驗證結果與已知限制見[驗收紀錄](ACCEPTANCE.md)。

### 具名正式任務｜歐桑模擬人物與完整 UI／美術交付指令

- 日期：2026-10-28；Boyi 確認 Jerry／歐桑已收到具名分工與完整交付要求通知，本次內容為正式任務。Boyi 管產品／體驗，Jerry 管全端整合／審查，歐桑管資料庫／Pro 協作與獨立完整製作。
- 新增[任務總入口](team/PROMPT_OUSANG_START.md)、[LW-SIM-001](team/PROMPT_SIMULATION_001.md)與[十三類完整美術規格](team/ART_DELIVERY_SPEC.md)，重寫 [UI 指令](team/PROMPT_UI_001.md)，更新具名看板／指引，取代小樣等核准與美術另期安排。
- 歐桑需一次交齊三組十五位人物、六場可玩劇場、全部元件狀態／轉場／App 代表縮圖／蛋與破蛋／Lumi、資料與資產清單、原稿／程式、測試及 Jerry 接入說明。這次交付的是正式任務文件，不代表成果已生成或已驗收，App 仍 v0.3.0。
- 十五位／三封面為測試／POC／封測 demo，正式版保留待評估；「人物劇場→情境體驗（示範角色）」為 Boyi 最新討論的待確認入口提案，沒有改正式路由或資料。
- 本次發布範圍限已確認任務與具名指引，先前獨立的變更管理草案仍保留本機，不混入本次發布；驗證為文件／連結／任務完整性、來源指紋與遠端讀回，不以先前產品測試冒充本輪執行。

### 共用草案發布｜變更同步與公告後發布（待正式定案／公告）

- 日期：2026-10-28；原先依使用者要求保留本機，後依 Boyi 最新指示「先把git推上去」先發布共用草案，不表示正式規則已定案或公告。
- 新增[變更同步規則](team/CHANGE_CONTROL.md)，涵蓋成員／職責、任務、產品／技術與存放規則的影響核對，以及定案、公告、發布與成員同步紀錄；兩層 AGENTS、共同指引與協作入口同步連入。
- 本批僅為 Markdown 文件發布，未代發公告；正式共同規則定案與公告紀錄仍待補，App 維持 v0.3.0。先前已發布的具名任務 `26e36c7` 不受影響；本次版本由包含本段的 Git commit 記錄。
- 驗證為相對連結、內容／差異與發布範圍核對；本輪不重跑或沿用歷史產品測試聲稱通過。

### 共同基準發布｜產品規格、存放規則與三人協作

- 日期：2026-10-28；使用者明確要求將目前版本、共同規格與檔案存放規則推送 `asixtw/life-world`，供夥伴協作。現有 App 與先前未提交的交會整合一起納入共同基準，App 維持 v0.3.0。
- 新增[共同規格索引](SPEC_INDEX.md)、[產品基準](PRODUCT_BASELINE.md)、[存放規則](STORAGE_RULES.md)與[分支／審查流程](../CONTRIBUTING.md)；交接入口以發布 commit 為準，保留舊本機快照的歷史記錄。
- 公開內容為程式、共用規格、工作包及虛構測試證據；實際 DB、媒體、秘密、私有備份及工作區外原型不發布。素材留存／刪除、正式計分與 AI 廠商維持待決。
- 本輪重跑 100 項後端與 14 項 Chromium 通過，詳見[發布檢查](GITHUB_PUBLISH.md)。下方未提交／未推送與 100／14 的其他敘述是各次歷史交付，勿誤讀為本次發布狀態。

### 文件與協作交付｜三人工作包（不升 App 版本）

- 日期：2026-10-28；來源為使用者要求實施「三人團隊分工方案」。已建立[協作入口](team/README.md)、角色分工、任務卡、流程／狀態、三份完整指令、交付模板及整合清單。
- 當期人力更正為三人、沒有專職前端；使用者負責產品，全端負責技術整合與審查，資料夥伴負責資料品質／分批 AI 製作。Codex 為工具，不算第四位人力。
- 暫定目標更新為 React＋TypeScript、保留 Python／FastAPI、PostgreSQL、前後端 GCP；第一輪帳密加邀請／復原碼，AI 供應商未定。這是待實作方向，現有程式仍為 v0.3.0／SQLite／原生前端。
- 保存含最新工作目錄的本機來源快照與受保護程式指紋，避免只以 Git HEAD `988c8d8` 交接；來源包不含使用者資料庫、憑證、虛擬環境或 Git 歷史。詳見[基準](team/BASELINE.md)。
- 驗證見[文件驗證](team/VALIDATION.md)：產品程式指紋、文件連結、任務完整性與快照核對。本輪不為文件新增 Python 產品程式或跑無關 TDD；不沿用先前 100／14 冒充本輪實測。
- 尚未製作 React 元件、執行 PG 遷移／GCP 部署、聯絡夥伴或推送 GitHub；工程任務均保留待領取／審查／阻擋狀態。

### v0.3.0｜交會取代星圖與完整體驗驗收

- 日期：2026-10-28。使用者先要求整合，再明確更正「交會取代星圖，整合完再做完整測試」；本輪已實作，未提交或推送 GitHub。
- 變化：故事聚焦、多人參與／直接互動、精確原文提及、人工身分配對與歷史、來源抽屜、來源展示撤回／恢復、焦點分頁、上一段與閱讀位置、收藏冊／人物卡串接。新頁面沿用原技術，不引入 React。
- 相容：舊 API 與去重保留，舊經歷只回填待核對，不猜測參與；事件合併不改逐筆人物來源；配對與更正不發分。實際資料先備份，22 個舊表內容指紋相同、完整性與外鍵通過。
- 體驗修正：核對返回保留摘要／下一步，慢速載入有回饋，來源與清單失敗可重試，未保存更正需明確捨棄，同場但未互動的故事仍可在人物卡查看。
- 本輪實測：**100 項後端、14 項 Chromium 旅程通過**；手機 390×844、桌面 1440×1050。300 人／103 段故事及模擬慢速條件的量測、截圖、紅燈／綠燈及限制見[整合與體驗報告](CONNECTIONS_ACCEPTANCE.md)。
- 邊界：真實 AI、月／週排程、3,000 人／實機負載、跨刷新探索歷史、全站來源元件等仍另項處理。配對持久保存，探索及未正式核對的頁面修改不等於伺服器已保存。

### v0.1.0｜核心本機閉環

- 日期：2026-10-27；Git 提交 `74b1fea`（同日），[提交紀錄](https://github.com/asixtw/life-world/commit/74b1fea87d82ce68a89a0be5d24751041263be6d)。
- 變化：訪客／本機帳號、Bio 與強制首目標、目標蛋後 Lumi 誕生、三項行動及週規律、經歷草稿保存／恢復、選填人物與升級續作、人工摘要／小數貢獻／後續任務／積分的交易保存與重送去重、補記、圖片佐證及人工成果完成。
- 限制：本機手動整理，非真實 AI；帳號未接受管身分，未做雲端部署。開發計分與媒體門檻不等於正式產品決策；當時排程為週規律及 28 日預覽。
- 證據：[U-01～06](context/LATEST_PRODUCT_DECISIONS_2026-10-27.md)、[需求](REQUIREMENTS.md)、[驗收的 v0.1 歷史紀錄](ACCEPTANCE.md)、[後端結果](TDD_GREEN.txt)、[瀏覽器結果](BROWSER_GREEN.txt)。當時結果為 63 項後端、3 條 Chromium 旅程通過。

### v0.2.0｜人物流程還原

- 日期：原還原／驗收文件記載 2026-10-27；Git 提交於 2026-10-28，`988c8d8`，[提交紀錄](https://github.com/asixtw/life-world/commit/988c8d82a21f6d2e83a37ae4a8cdd97f0d272ca4)。兩種日期分列，不改寫原驗收時間。
- 變化：世界／目標／紀錄／關係四導覽，首頁匿名星圖；關係星圖／收藏冊共用搜尋、透明排序與選取；多角色、分類、標籤及關注。
- 人物完整頁：三分頁、興趣／飲食／專長／習慣四維度、尚未了解狀態、人工確認來源、原文／日期／證據類型、同值加來源、衝突處理、撤回與歷史；另有明確人物關係、場合及合作目標。
- 互動事件：實體見面／電話／訊息／其他／未分類，手動分類與合併，同次多筆經歷不重算見面；舊角色與備註保留，舊經歷回填未分類，不重發積分。
- 流程串接：人物／合作目標帶入記錄及返回狀態；小劇場提供見面前準備、情境演練、傳達心意、相遇後回顧，私人筆記不寫正式事實／進度／積分，訊息只保存／複製。
- 限制：目前仍主要以單一 `person_id` 建立／確認經歷，沒有完整的逐經歷參與／提及分類或正式 Connections；真實 AI、小劇場 AI、新月／週排程及雲端另項處理。
- 證據：[原圖逐項還原與差異](PEOPLE_RESTORATION.md)、[17 項初始失敗紀錄](PEOPLE_TDD_RED.txt)、[後端 81 項結果](PEOPLE_TDD_GREEN.txt)、[瀏覽器 7 項結果](PEOPLE_BROWSER_GREEN.txt)。手機 390×844、桌面 1440×1050；未代表 Safari、實機、完整無障礙或負載已驗證。

### v0.2.0 內的維護｜繁體中文註解

- 日期：原導讀記載 2026-10-27；同上 2026-10-28 的 `988c8d8` 一併提交，未單獨升版。
- 變化：34 個自有程式／設定檔補中文註解，涵蓋 Python、JS、CSS、HTML、SQL、測試、腳本及設定；模板與字串不插入會改變內容的註解。
- 證據：[CODE_GUIDE_ZH](CODE_GUIDE_ZH.md)記錄語彙／AST、JS 語法、CSSOM、SQL 結構等相容檢查，以及當時後端 81 passed in 4.47s、Chromium 7 passed in 26.09s。與前一輪 4.76s／25.89s 分屬不同歷史執行。

## Connections 原型演進

### v0.1／v0.2｜提案背景

日期與檔案未獨立核實。使用者先前以 v0.1 描述焦點人物、共同經歷、參與者與相關故事，再提出 v0.2 的「故事起點 → 交會瞬間 → 路徑延伸」。v0.3 交接稿亦說明延續此方向；這裡只記設計脈絡，不宣稱取得並驗收過 v0.1／v0.2 原型。

### v0.3｜故事探索與人物提及

- 日期：2026-10-28；狀態為互動式前端測試原型，非團隊核准的 Figma／PRD／正式工程功能。
- 故事路線 B：海邊故事 → 小安 → 畢業後的小聚會 → 怡君 → 攝影散步；人物經由故事連接，同場不代表彼此熟識。
- 提及路線 A：合作需求確認會議（林先生、陳小姐實際參與）→ 張總待核對提及 → 原文高亮 → 人工配對 → 張總參與的另一段預算評估回顧。配對只確認身分，不改成會議參與者。
- 已有原型互動：中央故事、人物聚焦與其他故事、參與／提及分區、底部 Source Sheet、候選人物核對／略過、提及來源提示、收藏冊搜尋／分類／詳情、分開顯示參與故事及已配對提及、無參與經歷空白狀態、簡單上一步與重設。
- 來源抽屜呈現日期／種類／使用者審閱、來源說明、摘要、引用片段及人物出現方式；信任界線為審閱不等於第三人證實、提及不等於出席、身分配對不等於私人關係。
- 程式證據：`PEOPLE`／`STORIES` 為固定虛構資料，配對只加入記憶體 `confirmedMentions`，刷新／重設不保留；無 DB 或正式核對 API。候選只有預設單人，非完整同名辨識。`save()` 僅存人物／故事且最多 12 步，`render(true)` 重設捲動，未保存完整探索狀態。
- 驗證界線：交接稿自述 UX-01～09 的原型瀏覽器檢查；本輪只讀原型程式、交接與畫面，**未重新執行這些瀏覽器案例**，也無正式權限、儲存重試、撤回索引、300 人效能或完整無障礙驗收證據。

### 原型查證入口（本機工作區外部參考）

- 本機 `LifeWorld_Connections_v0.3/` 的 `DESIGN_HANDOFF.md`、`prototype.html`、`overview.png`。
- 本機 `LifeWorld_Workspace_2026-10-27/01_目前工作區/互動原型_待依最新決策修訂/index.html`、`LifeWorld_Master_Handoff_v1.1_AUTH_DRAFT/person360.html`。

以上是完整本機工作區的參考路徑，不是 GitHub 連結；原型位於 App 儲存庫之外，單獨下載 App 不包含它們。App 內的規格、功能說明與共同指引可獨立閱讀，不以外部原型作啟動前提。

## 後續工作及討論入口

| 工作 | 缺口與下一步 |
|---|---|
| 多人經歷與身分 | 手動整合已完成；後續評估 AI 候選、名片校對與新建人物草稿 |
| 故事探索 | 本頁路徑與返回已完成；收藏故事及跨刷新探索歷史仍可討論 |
| 共用來源與效能 | 評估全站 Evidence Viewer；300 人已量測，3,000 人／首次載入／實機與併發仍待驗證 |
| POC 與產品驗證 | 使用者指定 2026-11-13 為目標，已授權本機交會整合；對外展示範圍與 5～8 人理解驗證仍待團隊安排 |
| 其他 App 工作 | 真實 AI、月預設／週選用排程、正式身分與部署，見 [ROADMAP](ROADMAP.md) |

完整本機工作區另保留 `LifeWorld_Workspace_2026-10-27/04_後續開發/2026-10-28_Connections_v0.3_整合規劃.md` 與 `05_頭腦風暴/00_索引.md`，不隨此儲存庫發布。團隊接續以[共同規格](SPEC_INDEX.md)與[任務看板](team/TASK_BOARD.md)為入口；未定方案不能當作已授權的功能實作。

## 早前文件維護｜2026-10-28

建立本紀錄、完整研發指引及兩層 AGENTS 入口；將頭腦風暴的完成項轉入本頁，保留未整合與待決內容，新增後續規劃並修正入口。只變更 Markdown，未更動產品程式／API／資料庫／原始交接包，未推送 GitHub。


## Web部署來源與名稱統一main 2026 11 03

Build SA改為lw-build-main，部署目標改為lw-web-main，保留lw-web-runtime、lw-containers、唯一tag及digest部署；step、environment label與映像title同步main。現行部署README改名並更新入口，歷史驗證保留。僅本機設定與驗證，不改PG／FastAPI工程，不刪舊服務／分支，未操作GCP。見 [Web main交接](../deploy/README.web-main.md)。


## Step 10 4 原 FastAPI 新增 PG18 模式 2026 11 03

原本業務模組共用 SQLite／PostgreSQL DB介面；新增明確backend、pg8000／Private IP Connector準備、有界pool、owner交易鎖、型別與audit_seq邊界，沒有縮減API。新增非root API Dockerfile及只Build／Push的Cloud Build設定，Cloud Run業務預設關閉。權限審查SQL僅在本機合成PG執行，原工作樹／Web設定保留。實際驗證與未完成事項見 [工程交接](STEP10_4_PG_API_HANDOFF.md)。

## Step 11 FastAPI／PostgreSQL 整合至 main｜2026-11-03

合併 SQLite／PG18 Adapter、依賴鎖定、測試工具與非 root API 容器；API YAML 的 Build SA 改為 lw-build-main，仍只 Build／Test／Push，未加入 deploy。未來 API Trigger／Cloud Run 統一 lw-api-main、來源 ^main$；Web main 部署檔保持不變。原 dirty 工作樹保留，實際重新驗證與發布界線見 [Step 11 交接](STEP11_API_MAIN_INTEGRATION.md)。

## Step 18 受控 Tagged Revision 驗收工具｜2026-11-03

新增離線 plan 防護、只用既有 API 的合成 e2e、Token stdin／安全報告、唯一 canonical schema SQL 產生器、專用 life_world_e2e／lw_e2e_app 最小權限及清理腳本。保留主 Revision 100% 且業務關閉，未修改 App／Cloud Build／Dockerfile 或執行 GCP；工具及本機驗證見 [Step 18 交付](STEP18_API_E2E_ACCEPTANCE.md)。

## PR #11 合併前預檢修正｜2026-11-03

Plan 改為保留匯出時的來源批次／時間／SHA256，不能用建立時間刷新舊來源；執行時再核對 Plan 內容指紋與15分鐘時限。新增實際 Revision annotations 的 Direct VPC／相同設定檢查，保持既有API與基礎建設設定。退休流程也要求四份新來源，在刪除測試Revision前完成核對；驗收期間凍結配置仍屬必要條件。測試與限制見 [補正交接](STEP18_API_E2E_ACCEPTANCE.md)。

## PR #11 獨立複審｜2026-11-03

E2E SQL 的 PASS 列改與檢查同交易，不再依賴 client 的 ON_ERROR_STOP；權限核對補齊 PUBLIC／欄位級／DDL 路徑並改以 OID 支援非 superuser 管理者；00 不再接管既有 DB。預檢另要求測試修訂只有唯一 e2e 路由、單一容器及僅含已審查欄位的 Direct VPC interface；本機 harness 改以非 superuser 管理者執行交付 SQL。API、核心 DDL 與授權矩陣不變，見 [複審紀錄](STEP18_API_E2E_ACCEPTANCE.md)。

定點修正：權限核對由各權限總數改為逐表白名單；00 拆成建角色、建 DB、標記三階段，前段失敗時 session 維持唯讀，不再建立或改寫同名 DB。

### 2026-11-07｜GCP-144 核心介面修正候選（未部署）

修正環境標籤及依 GIS capability 的訪客保存提示；新增跨服務實例讀回、載入成功／失敗與提示瀏覽器測試。API 23 passed、Chromium 4 passed，均為明示隔離測試；線上 PostgreSQL、真實 GIS／AI Gate 仍未通過。見 [本輪驗收](testing/GCP144_CORE_ACCEPTANCE.md)。

### 2026-11-07｜GCP-144 今日整合候選（未部署）

局部整合Google／IAP安全基底、AI草稿、測試版提示與三次孵化；補Guest AI顯示、Fixture標示與既有Guest容量邊界。真實Staging DB/GIS仍待證據，不以本機fixture冒充上線。見[整合驗收](testing/GCP144_RC_ACCEPTANCE.md)。

## 2026-11-08｜GCP-144 RC v3（候選，未部署）

修復交付包版本／Patch基準混用，37檔完整Patch與Parent增量各自重建Tree並綁精確Commit。兩次真實Gemini 3.5 Flash-Lite HTTP200（360 input／121 output tokens、費用null），Browser完成編輯／確認／重送／刷新，僅既有合成SQLite；Call2空任務，不將人工任務當AI輸出。完整API424 passed／28 skipped，精確Commit及各類原始日誌以v3 Manifest為準。Owner最新目標為受IAP保護Staging POC，不自行公開或部署。詳見[RC v3驗收](testing/GCP144_RC_ACCEPTANCE.md)。

## 2026-11-08｜完整公開版核心候選（本機、未提交）

保留RC v3，新增規則式雙端來源情境、有限Behavior JSON、既有模型劇場端點的可操作UI與短期多輪；模擬筆記不回寫真實事實。新增模型收據metadata與獨立聲音開關、核准白名單及成功回執去重。新增範圍5項API／3項Chromium通過，未追加真模型呼叫，未重跑RC v3完整測試。素材逐項呈現待Owner核准；公開Gate尚未通過，見[功能矩陣](testing/PUBLIC_RELEASE_MATRIX.md)。

### Owner委任採用／補製與映像檔推進

已直接整合10張既有PNG／5個既有音效、新增3段可重製的原創程序BGM；所有新產出與沿用檔案分開記錄。原RC v3與PR19保留，新增候選在獨立分支固定來源後建置；未因素材委任自行執行Migration／GRANT或解除IAP。


### 2026-11-08：受保護Tag同源寫入修復

新增明確 LIFEWORLD_WRITE_ORIGINS，僅允許精確HTTPS Trusted Host的同源業務寫入；正式OAuth Origin及IAP audience推導不變。Tag Origin與正式Origin不同導致訪客POST403，並非業務旗標關閉（實際為true）。本輪針對Origin／CSRF／身分／Runtime測試38 passed，正式瀏覽器及Product PG閉環待驗收，不把本機測試當部署E2E。


### 2026-11-08：Google challenge精確Tag來源

Google challenge/exchange沿用既有WRITE_ORIGINS及Host同源限制；不能只修一般POST而留下Google第二層canonical-only Gate。26項針對性測試通過；未將工程SQLite／替身驗證器當真GIS或Product PG驗收。Client設定啟用仍須007/008與備份Gate，維持IAP。


### 2026-11-08：Release A 日期操作與核心閉環

有效原生日期可正式提交（HTTP201），先前本機畫面工具未能輸入日期，未重現後端提交Bug。新增使用Owner伺服器當地日期的「一週後／30天後」明確快捷，保留日期必填與人工最後提交；Google未配置時顯示狀態及訪客替代路徑。隔離SQLite＋無頭Chromium兩項閉環通過（含三習慣、三次孵化、人工確認、任務、進度、重送不重複獎勵與刷新）；35項Origin／Session／限流回歸通過。這些不是Product PG、真GIS或真模型驗收。


### 2026-11-08：v5.5 登出、登入管道與產品能力解耦

修正dirty停用登出與本機IndexedDB先於Session撤銷的卡住；加入可取消清理與HTTP重試。帳密管道政策、受限測試名單及一般註冊政策與Google Client分離，registered Owner共用AI/劇場授權。加入保守公開shared總額來源與不覆寫的單一測試Owner Seed。設定、安全限制與證據分類見[本輪契約](LOGIN_AND_PUBLIC_V55.md)。

## 2026-11-10｜四步經歷與人物關聯（Draft）

原文／媒體 → 目標活動量 → 人物角色 → 人工確認；同 Owner 角色、標籤與共同場合複用。待新增人物與經歷在確認交易內建立，普通日記不進交會，提及不計參與或見面。仍待 Code Review，未部署／未改 Alpha；[契約、限制與驗收](experience/2026-11-10/README.md)。
## 2026-11-09｜連線池歸還與 shutdown 定點修補

在68102f2獨立分支修正close後再入池競態、清理例外洩漏名額及首個資源close失敗中止其餘清理。維持非等待式shutdown，不改runtime或資料模型；完整生命週期競態仍列限制。見[驗證紀錄](testing/POOL_SHUTDOWN_REVIEW_20261109.md)。

## 2026-11-09 音訊／孵化生命週期增量

保留既有採用素材與三次孵化，補齊音效／BGM 停用、離頁、晚到播放取消、失敗重試、場景缺檔無聲退路及同一 DOM mount 去重。沒有新增媒體、資料模型或部署；[22 項前端契約與驗收界線](art/AUDIO_LIFECYCLE_20261109.md)。

## 2026-11-09 pool 生命週期隔離修補候選

以 66fd8d4 為基底，新增四個失敗重現，再以 mutex 內 Connector 清理責任移交、closed 檢查與局部參照修復；完整離線回歸 536 passed／17 skipped。這是未發布候選，不提升為真 PG、Cloud SQL 或部署驗收。詳細語義及保留風險見 [pool 審查](testing/POOL_SHUTDOWN_REVIEW_20261109.md)。

同日再加入 opener 計數與延後清理責任移交，保留 close 非等待語義；provider 錯誤與清理錯誤皆有合成覆蓋。最新完整離線回歸 540 passed／17 skipped，取代中間版本536結果；仍未發布。


### 2026-11-09 整合證據補充（取代上文「最新」的時間性敘述）

完整整合版離線回歸為 **549 passed、17 PG skipped、13 warnings**。上文540屬歷史pool階段結果。OSSANG先前專用PG18執行17必測全通過，但該次整體542 passed、2 failed、13 Node skipped，且早於最後整合；不能當成本head完整Windows回歸。新core在Windows實機記憶體載入的constructor及6個CLI拒絕probe已通過，僅證明fail-closed路徑，不是Windows全功能或ACL驗收。詳見 `CORE_SAFETY_INTEGRATION_20261109.md`（位於 docs/testing）。三線完整驗收仍未完成。

### 2026-11-12 v1.1資料契約稽核（只讀）

010快照與011本機候選的欄位/FK對照無差異；模板為空、Gold是人工預期，真背景AI NOT RUN。已分離輸入/輸出/正式採納，列出S07獎勵衝突、背景來源失效與九項profile寫入API相容性阻擋；不新增產品或模型呼叫。詳[v1.1稽核](integration/2026-11-12_DATA_CONTRACT_AUDIT/README.md)，維持Draft/NO-GO。

## 2026-11-12 · PR26 Soft Life 視覺候選

在 PR26 `804f3f4` 上適配已核實的 Soft Life 3D Lumi 主圖與獨立 CSS 主題，保留四主分頁、四步紀錄、登入及資料契約；未將展示站的多願望行為移入 App。初次程式測試通過；後續依授權保留新提交並接續 PR26 審查，不提升 App 版本，未合併或部署。[範圍、素材來源與驗證界線](SOFTLIFE_VISUAL_CANDIDATE_20261112.md)。

後續按既有 PR26 推送授權，在新基準 `846f250d` 乾淨套入相同視覺候選，保留生日／目標期間防呆與交接證據，沒有重寫原三個提交。

## 2026-11-12 · main 發布測試 Step 3 修正（1a02a82）與開放人物 AI 模擬

`1a02a82`（PR #26 合併）觸發的 Cloud Build 在 Step 3 `sqlite-and-real-pg18-tests` 有兩項失敗，後續建置、驗證、推送與發布都沒有執行：

- `tests/test_person_choices_frontend.py`：測試直接讀 `LIFEWORLD_NODE`，Step 3 的 `python:3.12-slim` 沒有 Node（其他 Node 測試沒有 Node 時會 skip，所以之前沒有暴露）。前端程式本身正確，有 Node 就通過。修正：Step 3 下載與 web 建置相同的 Node 24.22.2，核對官方 SHA-256 後才設定 `LIFEWORLD_NODE`，SQLite 與 PostgreSQL 兩輪都使用；原本因沒有 Node 而 skip 的前端測試也一起實際執行。
- `tests/test_public_relationship_engine.py`：F1（`fe1b684`）在 HTTP 與 Runtime 兩層把人物 AI 模擬寫死為 422 `simulation_not_released`，並刪除模擬路由的實作；這支測試沒有跟著改（當時沒有跑全套）。Jerry 於 2026-11-12 決定開放模擬、不再阻擋：移除兩道封鎖，救回 `fe1b684` 之前的路由實作與 Runtime 的 `simulation` 操作；F1 改寫的兩支測試還原為原本三支成功案例（與 `fe1b684` 之前逐字相同）。F1 以外的修正（F2 人物來源綁定、F3 媒體工作、F4 來源狀態投影）不變。
- 開放後全套測試暴露救回的路由有一個缺陷：`test_review_security_fixes.py::test_simulation_does_not_send_withdrawn_story` 失敗——交會故事撤回後，人物資訊仍以那則故事為來源送給模型（F1 封鎖期間這支測試只因整體被擋而通過）。修正：模擬只使用沒有被撤回的來源，和 `relationship_memory` 記憶用途同一條規則；人物資訊沒有可用來源就在呼叫模型前回 422 `confirmed_sources_required`。新增邊界測試：同一則資訊還有其他未撤回來源時仍可模擬，但只送出可用來源。

測試結果見 [ACCEPTANCE](ACCEPTANCE.md) 同日條目。

## 2026-11-12 · Step 3 PostgreSQL 測試庫與 alpha 同一套結構

Jerry 確認環境規則：本機連 Cloud SQL `life_world_e2e`，Cloud Run 連 `life_world_alpha`，Web 與 API 相同。Step 3 的合成 PostgreSQL 原本停在 11-02 的 31 表核心草稿，main 的程式已需要 010／011 的表，PostgreSQL 輪有 116 項失敗（過去因 SQLite 輪先失敗而沒有執行到）。改為以 alpha 010 結構快照＋011 建立，權限鏡像 alpha；剩下的落差逐項處理後兩種資料庫全套通過。alpha 待套用：011 四表與最小權限、`drafts` 的刪除權限（需 Owner 核准後在真實 alpha 執行）。

## 2026-11-12 · main 的 API 自動發布改為 alpha

`deploy/release.py` 的正式設定改為 `life_world_alpha`／`lw_alpha_app`，拒絕 dev 與 e2e；候選改照正式 revision 的完整設定部署，不再沿用服務範本（本機 e2e 部署會把範本換成 e2e 設定，11-05 起因此一直被擋）。先前已手動把 `lw-api-main` 100% 流量切到 alpha 版本，之後 main 的推送由 Step 8 自動發布。

## 2026-11-12 · web 自動發布允許公開存取

合併 `2bcf3ff` 後 web 建置 `ad6c953a` 在發布步驟被擋：`lw-web-main` 在 11-05 依免費網址教學改成公開存取，而 `release.py` 要求必須驗證。web 程式在那之後沒有修改，線上已是最新版。Jerry 確認保留公開：`release.py` 對 web 不再阻擋，API 仍必須驗證。

### 手機導覽、上手衡量與每週習慣

手機底部三頁平均分欄，點擊區高 60px。上手流程以瀏覽器工作階段衡量從歡迎頁到首次成功確認的毫秒數，第一方摘要可查落地、開始、首次確認、中位耗時和完成率。「每週運動 3 次」的三個預設習慣安排週一、三、五。目標詳情呈現本週實際安排與已確認的安排日。
