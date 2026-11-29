# 交接起點與版本保存

更新：2026-10-29。這份紀錄區分本機 v0.4 候選、前次已發布基準、暫定目標與歷史快照。

團隊目前只有 Boyi，由 Boyi 負責產品決策與核准，Life World PM 負責規劃、Codex 實作、測試與交付。Jerry 與歐桑的原分工已於 2026-11-29 停用。

原具名任務紀錄：Boyi（產品）、Jerry／jerry（全端）、歐桑（資料庫／Pro 協作）。本次新增[歐桑完整交付任務](PROMPT_OUSANG_START.md)，包含[十五位模擬人物](PROMPT_SIMULATION_001.md)與[完整美術／元件／動效](ART_DELIVERY_SPEC.md)，Boyi 已確認通知同仁並作正式任務；目前只有指引更新，成果未交付。共同起點須使用包含這次文件的 commit，不只使用舊 `d82171a`。

## GitHub 共用起點與 v0.4 候選

使用者已授權將目前 App、共同產品規格、存放與協作規則發布至 `asixtw/life-world`。團隊優先 clone 此儲存庫，以 Life World PM 核對的發布完整 commit 開工，記錄於每張任務卡；不是繼續依賴下方舊來源包。GitHub 的本文件隨發布提交保存，v0.4 候選測試見[本次發布檢查](../GITHUB_PUBLISH_V0_4.md)，前次發布見[歷史檢查](../GITHUB_PUBLISH.md)，開工步驟見[協作規則](../../CONTRIBUTING.md)。

2026-10-29 發布審查讀回的 GitHub `main` 為 `1c9d502f32688bcc3c73e4b99a2cc3724c179047`（App v0.3.0）；這是當時觀察值，不是 v0.4 發布成功證據。v0.4 發布前檢查見[本次檢查](../GITHUB_PUBLISH_V0_4.md)。發布後由整合負責人提供新的完整 commit；同仁先保護未提交工作，再整合指定版本。下方快照與指紋只核對歷史來源，不用來驗證已變更的 v0.4 程式。

## 目前程式

| 項目 | 已查核狀態 |
|---|---|
| App | 本機 v0.4.0，Python／FastAPI、SQLite、原生 HTML／CSS／JS；本次增量尚未推送 |
| 候選父版本 | `1c9d502f32688bcc3c73e4b99a2cc3724c179047`；發布前須重新核對遠端，不覆蓋同仁的新提交 |
| 可操作能力 | 單一目標、三個習慣、月／週日期安排、到期回顧與歷史；首目標與 Lumi、文字經歷／人工確認、人物四維度／來源、互動事件、小劇場、交會與配對 |
| 缺口 | 語音／圖片紀錄與真實 AI、Quiet UI、React／PG、容器與雲端部署；單一目標與月／週排程見[v0.4 驗收](../GOAL_FLOW_ACCEPTANCE.md) |
| 驗收依據 | [v0.4 驗收](../GOAL_FLOW_ACCEPTANCE.md)與[發布檢查](../GITHUB_PUBLISH_V0_4.md)記實際重跑；[交會報告](../CONNECTIONS_ACCEPTANCE.md)的 100／14 保留為歷史，不混作本輪結果 |

## 暫定目標（使用者可提出修改）

| 項目 | 方向／尚待實作 |
|---|---|
| 前端 | React＋TypeScript，Vite／React Router；核心頁先移植，沿用既有導覽與產品規則 |
| 後端與 DB | 保留 Python／FastAPI，遷移 PostgreSQL，保留 owner／ID／來源／精確貢獻／帳本 |
| 部署 | 前後端同在 GCP；Cloud Run Web 提供 React 靜態產物與 API 同源；Cloud SQL PostgreSQL、私人 Cloud Storage |
| 非同步／秘密 | Cloud Tasks 與受認證的私人 worker；Secret Manager 保存實際憑證；不是公開上傳 API key |
| 認證 | 第一輪沿用帳密，補邀請限制、登入保護與一次性復原碼；未選第三方身分供應商 |
| AI | LLM／STT／VLM 可獨立替換；不預設 OpenAI、Gemini 或其他廠商；辨識先產草稿 |
| 試用 | 5–8 人手機網頁；POC 不做原生 App；11/13 為目標，非全部上線承諾 |
| Vercel／Node.js | 前輪提案，本次未採用；不據此新增第二個後端或部署平台 |

現有 API 與 SQLite migration 不能直接充當 PG／雲端契約；由 Life World PM 依 LW-TECH-001 逐項核對後交 Boyi 核准。技術方向不代表本輪已授權或完成遷移工程。

## 歷史交接快照（v0.3 前的保存，非新共同起點）

首次來源以 `988c8d82a21f6d2e83a37ae4a8cdd97f0d272ca4`（v0.2）加上當時未提交的 v0.3 內容保存，後續已由共同發布接替。此處的「本輪」僅指首次快照製作當時。

- 受保護程式清單：[BASELINE_MANIFEST.tsv](BASELINE_MANIFEST.tsv)，記錄 App、測試、工具及套件設定的 SHA-256。它保存本輪開始時的產品程式，本輪結束時再逐檔核對。
- 完整來源快照位於 App 私有、已忽略的 `data/backups/team-handoff-20261028/`；其中 `LifeWorld_App_team_handoff_20261028.tar.gz` 是本輪交接文件與程式來源包，旁邊有整包 SHA-256 及成員清單。
- 來源包以 Git 可交付檔案清單白名單製作，含當下未提交但未忽略的程式與本包文件；排除 `.git`、`.venv`、資料庫、私有 `data/`、實際 `.env`、快取與原始工作區外部交接包。`.env.example` 可包含空白設定範例。
- 快照只保存來源與隔離測試所需內容，**不是使用者資料庫備份，也不是 Git commit／tag**；最初製作時沒有提交／推送，本次發布不將這份私有備份放入 Git。
- 包內原圖還原報告及測試截圖使用既有虛構測試素材。另有指向完整工作區的歷史連結，單獨解壓不含外部原型；本團隊入口、任務與指令可在 App 內獨立閱讀。

## 舊來源包收件者核對（僅適用無 Git 的歷史包）

1. 向產品負責人取得這份來源包與 SHA-256，不把 GitHub `988c8d8` 當作已含交會的新基準。
2. 解壓到新的工作目錄，依清單逐檔驗證產品指紋。不要覆寫原本工作目錄或匯入真實使用者資料。
3. 依 App README 建立自己的 Python 環境；尚未建立的 Node／React 環境，在 UI 任務展示目錄單獨建立並記錄版本。
4. 若只有來源包、沒有 Git 歷史，先建立自己的本機工作分支並記錄快照 SHA；不要以 Git 舊版三方合併基準推定差異。正式整合由全端依相同來源包核對。
5. 初次回報工具／版本、可投入時間及啟動／測試結果；沒有執行環境就先交規格與限制，不宣稱程式可執行。

文件驗證與快照核對結果見 [VALIDATION.md](VALIDATION.md)。
