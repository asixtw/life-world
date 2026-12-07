# TDD 與實際驗收紀錄

## 2026-12-07 每月複選 1207a

- `export LIFEWORLD_NODE=$(which node); for f in tests/frontend_*.cjs; do "$LIFEWORLD_NODE" "$f"; done` 執行 10 份前端測試，146 passed／0 failed／0 skipped。`frontend_repeat_rule.cjs` 共 33 passed，涵蓋每月固定日、月底、順位與星期的複選及取消、小月略過、預覽摘要、舊草稿相容和既有排程回歸。
- `git diff --check` 通過。6 份相關 Python 測試檔通過 AST 語法檢查。pytest 收集為環境 ERROR，缺少 pytest，安裝依賴時 PyPI DNS 解析失敗。Chromium、390×844 截圖、白名單走查及 SQLite 全套為 NOT RUN，由 Boyi 外部驗收。[重複規則規格](REPEAT_RULE_SPEC.md)

## 2026-12-06 LWP-26 1206g

- 以 `export LIFEWORLD_NODE=$(which node); for f in tests/frontend_*.cjs; do "$LIFEWORLD_NODE" "$f"; done` 執行 10 份前端測試，142 passed／0 failed／0 skipped。涵蓋每週延長與補齊、原期間例外、過去日期、連續延長、每月／舊資料提示，以及調整未來安排直接保存。紀錄於 `/workspace/lw-candidate-notes/node-all-frontend-1206g.log`。
- Browser core 109 passed、1 skipped，含 `test_repeat_editor_extension_fills_weekly_dates`、`test_repeat_editor_extension_preserves_weekly_exclusion`、`test_repeat_editor_extension_prompts_for_monthly_dates`，以及白名單 `test_registered_whitelist_extends_repeat_schedule[week|month]`。SQLite pytest 920 passed、104 skipped、1 xfailed。紀錄於 `/workspace/lw-candidate-notes/pytest-browser-core-1206g.log`、`/workspace/lw-candidate-notes/pytest-tests-1206g.log`。
- 390×844 白名單走查：每週延長後摘要「每週 一、三、五 · 整段期間安排 9 天」，10/28 維持 ✕，新增期間依規則補 ●；每月延長不自動補日期，日曆旁顯示「新增期間沒有自動安排，新日期請自己點選。」自檢見 `/workspace/lw-candidate-notes/self-audit-1206g.md`，截圖 `shots-1206g/cand1206g_week_*.png`、`cand1206g_month_*.png`。未改 schema。[重複規則規格](REPEAT_RULE_SPEC.md)

## 2026-12-06 LWP-26 1206f

- 重開週規則的 Node 回歸測試實作前 20 passed／5 failed，失敗涵蓋星期、快捷與例外還原。修正後全套前端 Node 共 10 檔，138 passed／0 failed／0 skipped。紀錄於 `/workspace/lw-candidate-notes/node-all-frontend-1206f.log`。
- `browser_tests/test_repeat_rule_whitelist.py::test_registered_whitelist_restores_weekly_exclusion_on_reopen` 已通過：重開選中每週一、三、五，10/28 顯示 ✕，直接保存後 dates 仍為 2026-10-30、2026-11-02、2026-11-04。每月案例維持 fallback。Browser core 105 passed、1 skipped；SQLite pytest 920 passed、104 skipped、1 xfailed。
- 390×844 白名單走查與自檢見 `/workspace/lw-candidate-notes/self-audit-1206f.md`，重開截圖 `shots-1206f/cand1206f_wl_13*.png`、`cand1206f_wl_14_*.png`、`whitelist-reopened-editor.png`。[重複規則規格](REPEAT_RULE_SPEC.md)

## 2026-12-06 LWP-26 1206e

- 實作前 `node tests/frontend_repeat_rule.cjs` 為 19 passed／2 failed，失敗涉及快捷選取與每日摘要。修正後以 `export LIFEWORLD_NODE=$(which node); for f in tests/frontend_*.cjs; do "$LIFEWORLD_NODE" "$f"; done` 執行 10 檔，134 passed／0 failed／0 skipped。紀錄於 `/workspace/lw-candidate-notes/node-all-frontend-1206e.log`。
- `browser_tests/test_repeat_rule_whitelist.py::test_registered_whitelist_weekly_exclusion_round_trip` 已通過：`test` 旗標加合成白名單帳號走真實登入與 `#goal-new`，API `dates` 為 2026-10-30、2026-11-02、2026-11-04；重開「調整未來安排」顯示「目前依已存日期安排」，週期分頁未選，日期與 API 一致。截圖 `shots-1206e/whitelist-*.png`。
- Browser core（含白名單案例）105 passed、1 skipped；SQLite pytest 920 passed、104 skipped、1 xfailed。390×844 白名單走查與手風琴自檢紀錄於 `/workspace/lw-candidate-notes/self-audit-1206e.md`。[重複規則規格](REPEAT_RULE_SPEC.md)

## 2026-12-06 LWP-26 首次設定版面修正

- 旗標開啟時，第三步以三列收合摘要呈現習慣與排程，保留預設節奏標題。單一展開面板重用 `GoalsUI.calendar()`／`changeCalendar()`，手機版固定主按鈕與上一步。390×844 預設收合頁高 935px（修正前 3370px），「就這樣開始」固定在首屏。
- `node tests/frontend_repeat_rule.cjs` 實作前曾紅燈（缺節奏標題、缺習慣名稱）。補上獨立載入時的標題跳脫後，該檔 20 passed。Node 前端全套 133 passed／0 failed／0 skipped。
- SQLite 全套 920 passed／104 skipped／1 xfailed。Chromium core 初跑 100 passed／4 failed／1 skipped（`mount_editor` 缺全域 `esc`）；`GoalsUI.calendar()` 補標題跳脫備援後，相關 15 案全過，全套重跑 104 passed／1 skipped。

## 2026-12-06 LWP-26 排程入口一致

- `candidate/1206c` 的 Node 兩次回歸紅燈分別重現首次設定只顯示收合區，以及舊曆改動後誤用過期規則。實作後全套 131 passed／0 failed／0 skipped，涵蓋每週、兩種每月規則、手動例外與重開直接保存。
- SQLite 透過既有 TestClient 喚醒相容層，920 passed／0 failed／104 skipped／1 xfailed。兩個相關瀏覽器測試檔共收集 13 個案例。Chromium 與 PostgreSQL 為 NOT RUN。[重複規則規格](REPEAT_RULE_SPEC.md)
- 沙箱外 Chromium core 初跑為 100 passed／2 failed／1 skipped（測試時鐘）。修正清空安排後的焦點時序及關閉旗標案例的身份攔截後，相關 13 案全過；全套重跑 102 passed／1 skipped。Node frontend_*.cjs 為 131 passed／0 failed／0 skipped。

## 2026-12-06 Alpha 每日業務寫入額度

- 1206b 候選修正沿用既有 `window_started_at`，以台北當日午夜的 UTC 時間作為日額度標記。標記不同即在首次寫入時歸 1，涵蓋當天白天的舊桶、昨天的桶及時鐘倒退。shared 來源閘以每日全站 20000 次的約 15% 設預設 3000 次／小時，再與每日全站上限取較小值。此輪無 schema 變更。
- 1206b 實作前新增額度案例 9 failed／3 passed。SQLite 額度契約 27 passed，相關回歸 43 passed／12 skipped。SQLite 全套 920 passed／0 failed／104 skipped／1 xfailed。Node 10 檔共 128 passed。重開直接保存、只改備註及延長的 Node 請求均保留手動例外。瀏覽器案例檔收集 6 項，Chromium 與 PostgreSQL 實跑為 NOT RUN。

上輪歷史結果如下。

- 實作前 5 failed，涵蓋舊桶拒絕、滿額錯誤碼與重送重複扣次。相關 SQLite 回歸 79 passed／0 failed／3 skipped，涵蓋台北午夜、舊桶原地重置、全站優先、失敗回滾、並行重送和既有來源限制。三項跳過均需要獨立 PostgreSQL 18。
- SQLite 全套首輪 907 passed／1 failed／104 skipped／1 xfailed。唯一失敗為人物表單測試缺少 `LIFEWORLD_NODE`，補設後納入上述相關回歸並通過。
- 首次設定的 Node 回歸 7 passed／0 failed。PostgreSQL 整合與 Chromium 為 NOT RUN。[發布關卡](../deploy/ALPHA_RELEASE_GATE.md#每日寫入額度驗收)

## 2026-12-06 目標重複規則審核修正

- Node 規則與編輯器 12 passed／0 failed。首次設定回歸 7 passed／0 failed。
- 旗標、帳號、目標及既有來源限制的相關 pytest 42 passed／0 failed。沙箱內使用定時喚醒的事件迴圈執行程序內 TestClient。
- Chromium 為 NOT RUN，已收集 10 個相關案例。390×844 版面及截圖待沙箱外驗收。
- 已實作於分支 feat/repeat-rule，待 Boyi 驗收。[重複規則規格](REPEAT_RULE_SPEC.md)

## 2026-12-06 目標重複規則

- Node 初始規則測試 0 passed／6 failed，實作後規則及編輯器 8 passed／0 failed。首次設定 Node 回歸 7 passed／0 failed。
- 唯讀月曆及首頁習慣的 pytest 分別為 5 passed／0 failed、8 passed／0 failed。直接用既有目標服務及隔離 SQLite 驗證建立、回讀與延長，均符合預期。額外的 HTTP TestClient 驗證停在測試環境初始化。
- Chromium 因沙箱拒絕本機連接埠綁定及 Chromium 程序的 `shutdown` 而無法執行頁面驗收。pytest 顯示 4 failed／29 errors，皆發生於啟動。本輪畫面、三下孵化回歸及截圖為 NOT RUN。乾淨基準重現啟動錯誤。
- 已實作於分支 feat/repeat-rule，待 Boyi 驗收。[重複規則與驗收案例](REPEAT_RULE_SPEC.md)

## 2026-12-01 PR #30 四首情境底樂

- Node 全套 116 passed／0 failed／0 skipped。pytest 全套 885 passed／0 failed／104 skipped／1 xfailed。Chromium 全套 420 passed／0 failed／0 skipped。
- Chromium 以 44.1 和 48 kHz 原生 Web Audio 渲染四首 AAC 接點，另驗證 390 與 1440 寬的音樂設定、孵化後換場，以及隔離錄音控制器在開始錄音前釋放音源。完成目標路由補驗 1 passed，確認狀態回應前未切曲，詳情與成果回顧均採回憶曲。
- 本機 FFmpeg 量得四首整合響度均為 −22.0 LUFS。檔案、循環及來源見[四首 AI 情境底樂 v1](art/AI_BGM_V1.md)。長時間耐聽、實體麥克風漏音及 Safari AAC 循環為 NOT RUN。

## 2026-11-30 PR #30 照片上傳與私人筆記 P0

- 後端紅燈由缺少筆記編輯／刪除路由，以及 Public Alpha 對 64 KiB 以上佐證 multipart 回 `413 alpha_body_too_large` 重現。修正後以真實 API 驗證界限、跨帳號與 CSRF 拒絕、人物設定版本的 404、原來源經歷保留，以及寫入 20,000 個跳脫字元的筆記。
- 在隔離 Public Alpha SQLite 服務上，Chromium 選入約 5.8 MB、EXIF 方向 6 的合成 JPEG。上傳收到 201，讀回 411,197 bytes 的 900×1,200 JPEG，色塊位置及 EXIF 都證實方向已轉正。另驗證損毀圖片、代理層 HTML 413、上傳期間防止重送，以及重試時保留原檔與感想。
- 兩張 390×844 Chromium 截圖已寫到 `/tmp/private-notes-p0.png` 與 `/tmp/goal-evidence-uploaded.png`。私人筆記畫面核對副標、三顆靈感、編輯與刪除。佐證畫面核對可回讀的相片及上傳成功狀態。
- 本輪驗收使用本機隔離資料。實機 iOS／Android 和正式環境為 NOT RUN。依版本庫的 Alpha PostgreSQL 權限快照，若沿用已記錄的權限，發布前需審核 `notes` 的 `UPDATE (content, title)`，以及 `notes`、`note_sources` 的 `DELETE`。本輪僅改程式與測試。

| 測試 | Passed | Failed | Skipped | XFAIL |
|---|---:|---:|---:|---:|
| Node 前端 | 79 | 0 | 0 | 0 |
| 本機後端全套 | 877 | 0 | 104 | 1 |
| 筆記與上傳護欄專項 | 22 | 0 | 0 | 0 |
| Chromium 主流程與 BGM | 44 | 0 | 0 | 0 |
| Chromium 筆記、照片、素材與完整旅程 | 36 | 0 | 0 | 0 |
| Chromium Public Alpha 佐證補驗 | 1 | 0 | 0 | 0 |

原筆記瀏覽器測試依核准文案更新，並精確選取新增表單的「筆記內容」欄位。圖片測試核對長邊上限與旋轉後比例，容許高密度圖片為達檔案容量再縮小。全套後端依既有測試前提設定 `LIFEWORLD_NODE`，環境條件不足的案例維持原有跳過及預期失敗標記。

## 2026-11-30 PR #30 私人筆記整併

- 後端先以兩個新案例確認紅燈。有效身分的模擬請求原先進入來源檢查並回傳 422，正文單欄位的筆記寫入原先因缺少 `kind`／`title` 回傳 422。修正後以 spy 核對停用請求零來源讀取、零費用預留及零模型呼叫。另核對舊筆記資料、跨帳號隔離、人物設定回執與正式紀錄、連勝、進度、積分的完整性。
- 原本的產品瀏覽器案例保留，四用途入口、標題、用途選擇、AI 多輪輸出和新筆記選來源的斷言改成此次核准的單一表單、正文保存、舊來源回讀及零模擬請求。後端舊契約案例明確開啟旗標並使用合成傳輸，繼續檢查來源撤回、歷史輸入和權限。獨立展示原型的驗收範圍沿用原設計。
- 390×844 Playwright 截圖位於 `/tmp/private-notes-list.png` 與 `/tmp/person-card-private-notes.png`，分別從紀錄次要連結與人物卡進入。畫面檢查包含同名標題、隱私提示、純文字表單、筆記清單、人物篩選，以及底部主分頁。

| 測試 | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Node 前端 | 78 | 0 | 0 |
| SQLite 後端及音訊／前端回歸 | 111 | 0 | 0 |
| Chromium（誕生 8、上手 4、今日 4、登出 4、指南 20、BGM 4、人物 4、完整旅程 4、公開核心 3） | 55 | 0 | 0 |
| 隔離 PostgreSQL 18 補驗 | 11 | 0 | 0 |

首次合併收集遇到兩份 `test_bgm_seamless.py` 同名，改在各自套件執行。Chromium 初跑的單一失敗來自新案例直接以 `list.append` 註冊事件。改用 Playwright 接受的函式後，單案及完整 Chromium 複驗皆通過。驗收限本機隔離資料與合成模型。埠 8013 與 55433 已關閉，原 8001 仍在監聽。

隔離瀏覽器服務使用以下命令。SQLite 與時鐘檔都在 `/tmp` 下，PostgreSQL 補驗使用另開的合成 PG18 容器，測試模型使用替身。

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m browser_tests.clock_server \
  --data-dir /tmp/lw-b12-browser.mffutk/data \
  --clock-file /tmp/lw-b12-browser.mffutk/clock --port 8013
```

```bash
node --test tests/*.cjs

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  tests/ai/test_ai_runtime.py tests/test_evidence_notes.py tests/test_people.py \
  tests/test_persons.py tests/test_persons_fixes.py tests/test_public_relationship_engine.py \
  tests/test_review_security_fixes.py tests/test_public_release_acceptance.py \
  tests/test_public_closed_gate.py tests/test_rc_security.py tests/test_bgm_seamless.py \
  tests/test_frontend_audio_birth_lifecycle.py tests/test_frontend_today.py \
  -q --tb=short -p no:cacheprovider --junitxml=/tmp/lw-b12-browser.mffutk/backend.xml

LIFEWORLD_TEST_URL=http://127.0.0.1:8013 \
LIFEWORLD_TEST_CLOCK_FILE=/tmp/lw-b12-browser.mffutk/clock LIFEWORLD_PRIVATE_NOTES_SCREENSHOTS=/tmp \
PYTHONPATH=/tmp/lw-pytest-wakeup:tests PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  browser_tests/test_birth_interaction.py browser_tests/test_onboarding.py browser_tests/test_today.py \
  browser_tests/test_logout_recovery.py browser_tests/test_product_guide_integration.py \
  browser_tests/test_bgm_seamless.py browser_tests/test_people.py browser_tests/test_journey.py \
  browser_tests/test_public_core_additions.py \
  -q --tb=short -p no:cacheprovider --junitxml=/tmp/lw-b12-browser.mffutk/browser.xml
```

PG18 補驗在新開的 `127.0.0.1:55433` 執行。環境中的 `LIFEWORLD_TEST_PG_PASSWORD` 使用本次合成容器的臨時密碼。

```bash
export LIFEWORLD_TEST_PG_HOST=127.0.0.1 LIFEWORLD_TEST_PG_PORT=55433 LIFEWORLD_TEST_BACKEND=postgresql
export PYTHONDONTWRITEBYTECODE=1
.venv/bin/python scripts/pg_test_bootstrap.py
.venv/bin/python -m pytest \
  tests/test_evidence_notes.py::test_body_only_note_preserves_legacy_notes_and_formal_progress \
  tests/ai/test_ai_runtime.py::test_simulation_is_disabled_before_reading_sources_or_spending \
  tests/test_postgres_integration.py::test_catalog_types_constraints_ownership_and_no_theater \
  tests/test_persons_fixes.py -q --tb=short -p no:cacheprovider
```

## 2026-11-30 PR #30 獨立誕生主舞台

- 新訪客保存首個目標後，原版驗收先在 `#world` 與預期 `#birth` 的斷言出現紅燈。新版通過獨立路由、導覽及待辦／習慣隱藏、三次觸控與鍵盤輸入、650ms／250ms 動畫鎖、正常動態小於 3.5 秒、重整接續及按鈕確認後才進世界。390×844 與 1440×844 的文案、主舞台和進入按鈕皆在首屏。
- 測試確認 `egg-fine → egg-deep → first-hatch` 的呼叫與 Chromium 原生播放。開啟聲音偏好時，世界 BGM 在誕生場景以 Web Audio 開始循環，按按鈕進世界時沒有停播或重啟。三首正式 BGM 的解碼、接縫與多聲部測試均通過。
- 首次確認驗收計入「走進我的世界」，共 11 次操作。保留 60 秒、三習慣首屏、寫入次數及重送冪等的斷言。PWA 模擬每次讀取延遲 120ms 時，初測桌面重整儀式出現版面位移。讓主舞台跨欄後，320、390、768、1440 四種寬度的 `#birth` 冷啟 CLS 複測皆為 0。
- 目標、世界與音樂測試使用本機隔離資料。隔離埠 8012 已關閉，原本的 8001 仍在監聽。實體裝置與部署驗收為 NOT RUN。

| 測試 | Passed | Failed | Skipped |
|---|---:|---:|---:|
| `node --test tests/*.cjs` | 76 | 0 | 0 |
| `test_birth_interaction.py` | 8 | 0 | 0 |
| `test_onboarding.py` | 4 | 0 | 0 |
| `test_today.py` | 4 | 0 | 0 |
| `test_logout_recovery.py` | 4 | 0 | 0 |
| `test_product_guide_integration.py` | 20 | 0 | 0 |
| `tests/test_bgm_seamless.py` | 3 | 0 | 0 |
| Alpha、測試帳密、PWA 與前端契約補驗 | 20 | 0 | 0 |
| 完整旅程與舊目標精靈補驗 | 9 | 0 | 0 |
| 重整、首次設定與第一筆快速確認複驗 | 6 | 0 | 0 |

隔離服務以 `.venv/bin/python -m browser_tests.clock_server --data-dir /tmp/lw-b10-browser.J2qaN4/data --clock-file /tmp/lw-b10-browser.J2qaN4/clock --port 8012` 啟動。關鍵測試命令如下。

```bash
node --test tests/*.cjs
LIFEWORLD_TEST_URL=http://127.0.0.1:8012 LIFEWORLD_TEST_CLOCK_FILE=/tmp/lw-b10-browser.J2qaN4/clock \
  PYTHONPATH=/tmp/lw-pytest-wakeup:tests PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest \
  browser_tests/test_birth_interaction.py browser_tests/test_onboarding.py browser_tests/test_today.py \
  browser_tests/test_logout_recovery.py browser_tests/test_product_guide_integration.py tests/test_bgm_seamless.py \
  -q --tb=short -p no:cacheprovider --junitxml=/tmp/lw-b10-key.xml
```

用同一服務網址與 `PYTHONPATH` 補驗。

```bash
LW_PWA_EVIDENCE_DIR=/tmp/lw-b10-pwa .venv/bin/python -m pytest \
  browser_tests/test_public_alpha_ui.py browser_tests/test_public_password_browser.py \
  browser_tests/test_lw_pwa_baseline.py tests/test_frontend_audio_birth_lifecycle.py \
  tests/test_frontend_today.py -q --tb=short -p no:cacheprovider --junitxml=/tmp/lw-b10-extra.xml
LIFEWORLD_TEST_CLOCK_FILE=/tmp/lw-b10-browser.J2qaN4/clock .venv/bin/python -m pytest \
  browser_tests/test_journey.py browser_tests/test_goal_flow.py -q --tb=short -p no:cacheprovider
.venv/bin/python -m pytest \
  browser_tests/test_birth_interaction.py::test_unfinished_birth_is_shared_by_world_and_birth_after_reload \
  browser_tests/test_onboarding.py browser_tests/test_today.py::test_first_confirmation_within_eleven_clicks \
  -q --tb=short -p no:cacheprovider
```

Playwright 截圖位於 `/tmp/birth-mobile-egg.png`、`/tmp/birth-mobile-cracked.png`、`/tmp/birth-mobile-hatched.png` 與 `/tmp/birth-desktop-hatched.png`。舊測試產物已恢復至原版本。設計盤點見[獨立誕生主畫面](ux/HERITAGE_RESTORE_PR30.md#獨立誕生主畫面)。

## 2026-11-30 PR #30 心血還原與前端反應速度

- Browser 首次流程驗證兩個孵化入口、三下順序、Lumi 第三下才出現、正常動態全程少於 3.5 秒、三段音效呼叫、重整接續與減少動態。390×844 保留今日三個「做完了」、48px 頂欄與四個 60px 底欄按鈕。首次確認上限 10 次，測試中的上手時間在 60 秒內。
- 登出延遲 2 秒時，歡迎頁在 300ms 內切換，伺服器尚未撤銷期間不顯示私人世界。另驗證撤銷失敗可重試、重新整理保持在歡迎頁、本機媒體逾時的退路及 Google 同 Owner 表單保留。確認失敗恢復操作，重送不重複入帳。
- Chromium 完整收集 44 檔、397 案。以 `PYTHONPATH=tests` 執行 `.venv/bin/python -m pytest browser_tests -q --tb=short`。最後一輪用同一 pytest 命令選取完整收集的五組檔案，跨日案例先獨立執行一次，主服務為 `LIFEWORLD_TEST_URL=http://127.0.0.1:8021`，並設定同一隔離時鐘的 `LIFEWORLD_TEST_CLOCK_FILE`。第一輪分組共 394 passed／3 failed／0 skipped。三案因並行等待或手機底欄遮住操作而失敗，單進程與關鍵流程一起複測為 **30 passed／0 failed／0 skipped**。合計 397 個唯一案例均已通過。
- `node --test tests/*.cjs` 為 **76 passed／0 failed／0 skipped**。以 `LIFEWORLD_NODE` 指定本機 Node，執行 `.venv/bin/python -m pytest -q tests/test_frontend_audio_birth_lifecycle.py tests/test_frontend_today.py tests/test_person_choices_frontend.py` 為 **7 passed／0 failed／0 skipped**。
- 服務 8011、8021、8022 都已關閉。Google 驗證使用本機 GIS／驗證器替身。真實 OAuth、實機手機及部署延遲為 NOT RUN。互動盤點與請求數見 [PR #30 心血還原](ux/HERITAGE_RESTORE_PR30.md)。

## 2026-11-29 Linux 瀏覽器回歸

- 即時服務的測試日期以帳號時區及伺服器時鐘為準。Alpha 與 Google 替身保留各自的固定時鐘。唯讀比對排除每次請求重新產生的 `user.server_now`，其餘世界狀態照常比對。
- 測試伺服器、日誌及新增截圖使用暫存目錄，測試不再依賴 macOS 的 `/private/tmp`。早期驗證截圖仍可用 `LIFEWORLD_UX_ARTIFACT_DIR` 指定。子程序預設使用目前 pytest 的 Python，可由 `LIFEWORLD_API_TEST_PYTHON` 覆寫。
- Google 交換測試預設自行在隨機本機埠啟動。手動模式可用 `.venv/bin/python -m browser_tests.google_transition_server --data-dir "$(mktemp -d /tmp/lw-google.XXXXXX)"`，再以 `GOOGLE_TRANSITION_TEST_URL=http://127.0.0.1:8010` 指向該實例。
- 紀錄測試依序操作原文與時間、目標與數量、人物和核對。AI 案例走原有授權流程，素材的無辨識服務案例使用獨立 fixture。

在第一個終端機啟動隔離服務。新時鐘檔預設為 `realtime`，`--synthetic-ai` 只啟用本機替身。

```bash
lw_browser_dir=$(mktemp -d /tmp/lw-browser.XXXXXX)
printf '%s\n' "$lw_browser_dir/clock"
.venv/bin/python -m browser_tests.clock_server --data-dir "$lw_browser_dir/data" \
  --clock-file "$lw_browser_dir/clock" --port 8001 --synthetic-ai
```

在第二個終端機把 `LIFEWORLD_TEST_CLOCK_FILE` 指向同一份時鐘檔。到期回顧測試會暫時調時，結束後還原。

```bash
LIFEWORLD_TEST_CLOCK_FILE=/tmp/lw-browser.XXXXXX/clock PYTHONPATH=tests \
  .venv/bin/python -m pytest browser_tests -q --tb=short
```

本輪後端 846 passed、0 failed、96 skipped、1 xfailed，使用沙盒外置的 asyncio pipe 相容層。Node 前端 7 個測試檔通過。隔離啟動器與 API 冒煙測試 4 passed，含 2034 年 12 月時鐘、AI 授權與預留及 Google 替身交換。Chromium 收集 368 案，啟動遇到 `shutdown: Operation not permitted`，瀏覽器操作為 NOT RUN。

## 2026-11-29 MLP P0 3D 房間、使用指南與音訊

- `LIFEWORLD_NODE=$(which node) .venv/bin/python -m pytest -q -p no:cacheprovider --ignore=browser_tests`：844 passed、96 skipped、1 xfailed。
- 前端單元：`tests/frontend_today.cjs`、`frontend_birth_lifecycle.cjs`、`frontend_audio_lifecycle.cjs`、`frontend_softlife.cjs` 全部通過。
- Chromium（隔離服務 `127.0.0.1:8001`）：`browser_tests/test_today.py`、`test_onboarding.py`、`test_lw_pwa_baseline.py`、`test_lw_pwa_shell.py` 與 `tests/test_pwa_install.py` 共 34 passed，含 390×844 首屏三個「做完了」、頂欄 ≤48px、3D 房間／目標蛋載入、使用指南與首次提示消失。
- 21 支寫死日期的舊瀏覽器案例本輪未改動。

## 2026-11-29 MLP P0 快速確認、手機頂部列與狀態文案

- 原 pytest 命令受沙盒 Unix socket 寫入限制而中止。使用 repo 外既有的 pipe 相容層執行 `PYTHONPATH=/tmp/lw-pytest-wakeup LIFEWORLD_NODE=$(which node) .venv/bin/python -m pytest -q -p no:cacheprovider`，844 passed / 0 failed，96 skipped，1 xfailed。
- `PYTHONPATH=tests .venv/bin/python -m pytest browser_tests --collect-only -q -p no:cacheprovider` 收集 367 項。瀏覽器操作 NOT RUN。待驗項目包括 390×844 首屏、48px 頂部列、原有功能入口、桌面導覽及快速確認的空白／零值提示。

## 2026-11-29 MLP P0 首次體驗微調

- 使用 repo 外既有 asyncio pipe 相容層執行 `PYTHONPATH=/tmp/lw-pytest-wakeup LIFEWORLD_NODE=$(which node) .venv/bin/python -m pytest -q -p no:cacheprovider`。844 passed / 0 failed，96 skipped，1 xfailed。
- `PYTHONPATH=tests .venv/bin/python -m pytest browser_tests --collect-only -q -p no:cacheprovider` 收集 366 項。瀏覽器操作 NOT RUN。案例涵蓋訪客保存說明展開、手機與桌面蛋圖尺寸和置中、孵化與重整文案、英文小標移除及清理按鈕顯示。

## 2026-11-29 MLP P0 今天、快速確認與慶祝

- `/state` 依帳號時區回讀已採計的習慣與實際數量，已驗證跨日、帳號隔離、草稿和待採計不計入習慣完成數。
- `LIFEWORLD_NODE=$(which node) .venv/bin/python -m pytest -q -p no:cacheprovider` 受沙盒 Unix socket 寫入限制而逾時。改用儲存庫外的暫存 asyncio pipe 相容層執行相同套件，844 passed / 0 failed，96 skipped，1 xfailed。PG18 實機 NOT RUN。
- `PYTHONPATH=tests .venv/bin/python -m pytest browser_tests --collect-only -q -p no:cacheprovider` 收集 366 項。Chromium 操作 NOT RUN。新增 390×844 首屏、首次確認 ≤8 次點擊、減少動態效果、重整不重播及確認回應遺失後冪等重送案例。人物案例驗證三分頁及直接開啟 `#people`。

## 2026-11-29 MLP P0 首次使用與主導覽

`LIFEWORLD_NODE=$(which node) .venv/bin/python -m pytest -q -p no:cacheprovider` 套用 repo 外暫存的 asyncio pipe 相容層後為 841 passed、0 failed、96 skipped、1 xfailed。原命令受沙盒的 Unix socket 寫入限制卡住。Chromium 手機／桌面兩案例在啟動時各出現 1 個環境 ERROR，瀏覽器操作 NOT RUN。PG18 實機驗證 NOT RUN。

## 2026-11-29 MLP P0 每日連續紀錄與 Lumi

純函式 16 passed，SQLite 訪客整合 1 passed（基準版本因缺少 `streak` 失敗）。完整後端 838 passed、0 failed、96 skipped、1 xfailed。沙箱禁止 asyncio 內部 socket 寫入，整合與完整測試以暫存的本機 pipe 相容層執行。PG18 實機驗證 NOT RUN。

## 2026-11-07 GCP-144 孵化互動

隔離Chromium `browser_tests/test_birth_interaction.py -q --tb=short`：4 passed（桌面／觸控，各含reduced motion）。驗證三次點擊、動畫鎖及第三階段揭露。完整後端旅程未重跑；線上與DB驗收不在此證據範圍。詳見[盤點與限制](art/README.md)。

## 首次自動部署已知失敗修復（2026-11-05，合併前檢查）

基準 `1cd3458`：Web 在發布步驟找不到 PATH 上的 python3，API 舊契約讀取已移除的 images。API 單檔先重現 1 failed／2 passed；新增發布容器契約亦先重現舊映像不符，修正後 `.venv\Scripts\python.exe -X utf8 -m pytest --noconftest tests/test_api_build_config.py -q --tb=short -p no:cacheprovider`：3 passed、0 failed、0 skipped。兩份 YAML 解析及發布入口契約通過，`release.py` 與基準逐位元內容（統一換行後）一致，候選／回滾邏輯未修改；未重跑完整 API 測試。

Windows／既有 WSL 無 Docker CLI，本機容器檢查未執行成功；經使用者明確同意，僅提交一次無原始碼、無部署的 Cloud Build `8eab4a4f-ef32-4dd4-8812-f24e854945e9`，結果 SUCCESS。官方 google-cloud-cli:slim（digest `sha256:8a50079dfc4b164aa5e83926bef5f9b305b93e80f82d40fabd836da4830dd08e`）實際 PATH 無 python3，但映像自帶 `/usr/lib/google-cloud-sdk/platform/bundledpythonunix/bin/python3` 可匯入發布器所需標準庫並呼叫 gcloud 592.0.0，日誌為 RELEASE_RUNTIME_CHECK=PASS。兩份 YAML 改用該官方映像與已驗證絕對入口，不另安裝套件。

Web 來源唯讀核對：00004-rmt 於台北時間 2026-11-03 17:45 建立，commit e9f9661；00005-qtk 於 2026-11-05 17:18 建立，commit 4ece786，creator 為 lw-build-main，digest 與既有 Web Trigger 的成功 Build `da542cb1-7aea-4083-a617-13e9c3186266` 結果完全一致，早於本次 CI/CD 啟用失敗。未因此修改流量。本節僅記合併前驗證，不代表修復後的正式發布已通過。

## 自動 CI/CD 最終準備（2026-11-05，續 e368379）

先以虛擬時間新增兩個鎖等待案例，舊版實際 2 failed（180 秒提前結束，無法等到第 240 秒／不足 900 秒），修正後僅重跑直接相關檢查：`.venv\Scripts\python.exe -X utf8 -m pytest deploy/tests/test_release.py -q --tb=short -p no:cacheprovider -k 'lock or cancelled or rollback_cannot or older_rebuild'`：9 passed、15 deselected、0 skipped；Python AST／Web timeout 基本檢查通過。第一次相關檢查為 6 passed、3 failed，三項均因沙箱 TEMP 的 WinError 5 無法 chdir，改以正常 TEMP 執行後上述 9 項通過，未修改案例放寬斷言。Web／API `--preflight` 本輪各通過，未出現 Traffic has no resolved revision。未重跑整套測試、未部署／改流量。IAM 專案直接政策僅 Logging Writer／Run Developer，自身 policy 為空，角色定義不含兩項待查權限；有效權限因 Troubleshooter API 未啟用、組織政策查詢 403 而未能完整確認，不標為通過或確定缺少，也未修改 IAM。安全解除遺留鎖僅有文件程序，未實際執行。

## 自動 CI/CD 發布護欄（2026-11-05）

本輪 `python -X utf8 -m unittest discover -s deploy/tests -p 'test_*.py' -q`：31 passed、0 failed、0 skipped。只測 YAML／Bash、合成發布控制平面及關鍵來源／CAS／回滾邊界；沒有執行 Cloud Build、Artifact Push 或正式流量發布。新增函式先重現 10 項未實作失敗；發布回應遺失先重現錯誤流量保留，再補上回滾與取消後恢復 journal。API 唯讀 `--preflight`、兩服務的 Cloud Run `validateOnly` 請求格式檢查成功，沒有讀 Secret 值或 Cloud SQL 資料。兩個既有 Trigger 只修改 includedFiles 並讀回 Web 19／API 12 項，來源與 SA 未變；首個 PATCH 缺必要 query 欄位遭 400 拒絕，補齊後成功，未啟動建置或修改 IAM／流量。既有 React、SQLite／PG 與容器驗證步驟原樣保留，並未以本輪結果冒充重跑。完整機制、一次性權限及啟用界線見 `deploy/README.web-main.md`、`deploy/README.api-main.md`。

## v0.4.0 單一目標與三個習慣（2026-10-28～29）

本輪實測 **137 項後端、19 項 Chromium 全數通過，0 失敗、0 跳過**。涵蓋分步建立、月／週日期、返回草稿、到期回顧、逐筆採計、歷史與原有完整回歸；27 個既有資料表原欄位遷移前後一致。完整命令、有效紅燈、手機／桌面圖與限制見[單一目標驗收](GOAL_FLOW_ACCEPTANCE.md)。下方數字是各舊版本當時結果。2026-10-29 發布準備另行重跑的命令與結果見[v0.4 發布檢查](GITHUB_PUBLISH_V0_4.md)，不覆寫初次 TDD 證據。

## Windows 環境安裝修正（2026-10-30）

`greenlet` 3.2.5 沒有任何 Windows 預編譯檔，`python scripts/setup.py` 在沒有 C++ 編譯器的 Windows 會失敗。`requirements.lock` 改為 Windows 鎖 3.2.4，其他平台維持 3.2.5，保留其 Python 3.9／3.10 結束時崩潰的修正；並補鎖 Windows 專用的 `colorama` 0.4.6。`scripts/setup.py` 另增加損壞環境重建、移除鎖定外套件與 `--check` 比對。`greenlet` 僅供 Playwright 使用，App 仍為 v0.3.0。

- 環境：Windows 11、Python 3.14.7、Playwright 1.60.0、greenlet 3.2.4。
- 紅燈／綠燈：`tests/test_dependency_lock.py` 先因鎖定 `greenlet==3.2.5` 失敗，改版後通過。Codex 兩輪獨立檢驗指出解析可被行末註解、等價版本寫法及其他 Python 條件繞過，也會誤判安全寫法；補案例確認紅燈後，改以 `packaging` 依版本語意及 Python 3.9～3.14 判斷。
- 測試規格修正：`tests/test_setup_script.py` 原有「直譯器無法啟動就重建」兩項案例已改為「暫時性失敗不得清除環境」。依據是 Codex 注入一次性 `PermissionError` 證實原行為會誤刪可用環境，且探測沒有期限；改為只依 `pyvenv.cfg` 記錄的基礎 Python 判斷損壞，不執行直譯器。
- 安裝：全新環境執行 `python scripts/setup.py` 成功，Windows 生效的 35 項鎖定套件全數安裝，除 pip 外沒有未鎖定套件。基礎 Python 路徑失效的 `.venv`（結束碼 103）可由 `setup.py` 重建，環境完整時不重建。
- 環境同步：`setup.py --check` 直接比對已安裝版本與鎖定檔，取代先前的安裝指紋。實測版本變更、套件遺失、移出鎖定檔的 `tomli` 都能同步；只改換行不會重裝；安裝失敗時環境維持不一致，不會誤報成功。
- 平台：以 `pip install --dry-run --only-binary=:all:` 核對 Python 3.9／3.12／3.14 與 Windows x64／macOS arm64／Linux x86_64 的組合，均有預編譯檔；同一檢查對 3.2.5＋Windows＋Python 3.14 確實失敗。該檢查於鎖定檔分平台前執行，macOS／Linux 的 3.2.5 另由 PyPI 發行檔確認有預編譯檔。實際安裝只在 Windows 執行，macOS／Linux 未執行。Windows ARM64 沒有 3.2.4 預編譯檔。
- 後端：`.venv\Scripts\python.exe -m pytest -q`，**125 passed**。其中 `test_migration_preserves_legacy_rows_and_rewards` 原本在繁體中文 Windows（cp950）失敗，與本次依賴無關：`tests/test_connections.py:185` 的 `read_text()` 未指定編碼，無法讀取 UTF-8 遷移檔。已改為 `encoding='utf-8'`，斷言未變更。
- 瀏覽器：**14 passed**，由 Codex 於鎖定檔分平台後，在獨立複本以內建 Chromium 執行回報。此後 `requirements.lock` 未再變更，後續改動限 `setup.py`、測試與倉庫外的啟動檔，未重跑。此套件會覆寫 `docs/artifacts/connections` 的截圖，須在複本內執行或事後還原。
- 未驗證：真實重新開機未執行，以停止後重新啟動代替。未建立 CI 安裝矩陣，`NO_WINDOWS_WHEELS` 只防護已知版本，不保證未來版本都有預編譯檔。網站執行中更新鎖定檔不會同步，須停止網站後重新啟動。

## v0.3.0 交會與完整體驗（2026-10-28）

最新實際結果為 **100 項後端通過、14 項 Chromium 旅程通過**，含既有目標、草稿、人物及小劇場回歸，並驗證交會取代星圖後的來源、配對、返回與失敗退路。完整紅燈／綠燈、手機／桌面截圖、卡頓量測及 22 表資料升級檢查見[交會整合與體驗報告](CONNECTIONS_ACCEPTANCE.md)。下方是 v0.1／v0.2 歷史，不當成本輪結果。

日期：2026-10-27，Asia/Taipei。測試使用虛構內容與隔離資料，沒有把正式客戶或原交接範例當作真實資料。

## v0.2.0 人物流程還原

本輪最後實際結果為 **81 項後端測試通過、7 項 Chromium 瀏覽器測試通過**，包含原有 63 項後端案例與 3 條瀏覽器旅程。原圖逐張對照、手機／桌面截圖、紅燈與綠燈紀錄、資料升級及保留差異見 [人物流程還原驗收](PEOPLE_RESTORATION.md)。下方保留 v0.1 的歷史驗收紀錄，當中的 63／3 是當時結果。

## v0.1 歷史紀錄

## 測試驅動過程

1. 先建立 `REQUIREMENTS.md`，記錄 U-01～06、正常／異常／邊界，以及尚未正式裁定的開發設定。
2. 先撰寫 pytest 案例；最初沒有 `app.main` 時 import 失敗。加入只有 FastAPI factory 的紅燈殼後，**55 項測試全部失敗**；原始輸出保存在 [TDD_RED.txt](TDD_RED.txt)。
3. 實作 schemas、migration、session、領域交易及 API。第一輪為 54 passed／1 failed（尚未建立前端 JS）；前端檔案加入後 55 passed。
4. 補 8 項回歸測試，抓到原文空白／換行與密碼前後空白被自動裁切。保持測試要求，修改欄位處理後 **63 passed**。
5. 真實 Chromium 測試先抓到「切換到第二目標再升級時，貢獻欄位沒有重建」；修正表單恢復順序，保留所選目標、日期、原文與貢獻。
6. 新增「未保存記錄的導覽保護」紅燈案例，確認當時會直接離開而遺失內容；再實作保存草稿／繼續編輯／明確捨棄流程，維持原測試條件。
7. 真實瀏覽器三條旅程通過，涵蓋功能操作與手機畫面，並檢視桌面／手機截圖。

測試資料修正：一開始引用的 PNG 範例本身有損毀 CRC，改用 Pillow 產生且可驗證的 2×2 PNG 作正常案例；損毀／偽造圖片的拒絕測試仍保留。另將登入按鈕定位限縮到登入表單，避免同文案的背景按鈕造成 Playwright strict-mode 歧義；沒有放寬登入回讀斷言。

## 執行環境與結果

- Python 3.9.6；pytest 8.4.2；FastAPI 0.128.8；SQLite 本機檔案。
- 後端：`.venv/bin/python -m pytest -q`，**63 passed**。
- 瀏覽器：`.venv/bin/python -m pytest browser_tests -q`，**3 passed**。
- 瀏覽器為 Playwright 1.60.0 搭配實際 Chromium；1440×1050 桌面及 390×844 手機尺寸。
- 最後完整輸出見 [TDD_GREEN.txt](TDD_GREEN.txt) 與 [BROWSER_GREEN.txt](BROWSER_GREEN.txt)。

本機 sandbox 最初阻止套件下載、監聽埠號及 Chromium 的 macOS process 啟動；取得執行授權後已實際完成測試，不把被阻止的執行當成通過。

## 需求對照

| 需求 | 測試證據 |
|---|---|
| U-01 首目標與 Lumi 順序 | `test_first_goal_is_mandatory_and_lumi_is_born_after_commit`、瀏覽器 onboarding |
| U-02 人物升級、保留草稿 | `test_guest_person_gate_preserves_draft_and_claim_resumes`、跨目標升級完整旅程 |
| U-03 人工小數累計與去重 | partial／Decimal／revision／相同 key 不同內容／同草稿重送／4 執行緒併發測試 |
| U-04 佐證＋人工確認 | `test_goal_needs_evidence_and_explicit_human_confirmation`、上傳錯誤與跨目標證據、瀏覽器完成成果 |
| U-05 補記與積分 | 真實發生／提交時間分離、2001 年補記、同一請求重送 |
| U-06 人物選填 | guest 無人物確認、無目標經歷、升級後選填人物 |
| 隔離與保存 | 跨 owner 存取、失效 session、登出、資料庫重開、rollback 注入測試 |
| 模擬與真實分開 | 三種私人筆記不改人物統計、經歷、貢獻與積分 |
| 草稿復原 | API revision、瀏覽器刷新、登出登入、導覽前保存 |

## 畫面檢查

- [桌面世界首頁](artifacts/desktop-world.png)
- [手機世界首頁](artifacts/mobile-world.png)

使用真實 browser screenshot 檢查頁面內容、卡片、Lumi 呈現、導覽與表單；手機測試包含 `scrollWidth <= innerWidth`。主流程未捕獲 JavaScript pageerror。

## 驗收界線

以上證明本機 Python MVP 與本輪測試的行為，不代表舊交接包全部 98 案已逐案驗收，也不代表正式雲端認證／PostgreSQL／AI／部署已完成。未做 Safari、實機相機權限、完整無障礙稽核、負載與公開部署測試。

開發用計分、圖片條件、完成後更正等規則詳見 `REQUIREMENTS.md` 與 `ROADMAP.md`。目前不啟用未裁定的負向衰減與主動結束規則。


## Web main部署設定驗收 2026 11 03

本輪獨立工作樹由origin/main 0bf4ce2開工；9項部署契約、Docker內18檔55項React測試、TypeScript／Vite build、nginx -t及9項本機HTTP檢查通過。runtime為UID101，保留私人IAM原則；未執行GCP建置／Push／Deploy或雲端IAM驗證。完整命令與限制見 [Web main交接](../deploy/README.web-main.md)。


## Step 10 4 PG18 與 API 容器驗收 2026 11 03

完整本輪命令、實際通過數與限制見 [工程交接](STEP10_4_PG_API_HANDOFF.md)。新增PG18真實約束／角色／identity、兩個獨立App並行、去重與rollback；容器測試含8080／自訂PORT、health／ready、nonroot及各層秘密排除。既有SQLite歷史資料案例保留。GCP連線、Cloud Build、部署及UI瀏覽器驗收未執行，本輪結果不能作雲端部署成功證據。

## Step 11 API main 整合驗收｜2026-11-03

由最新 main 4b920e8 建立隔離工作樹，保留 Web main 與 Step 10-4 完整工程；本輪 Windows／Linux SQLite 各 231 passed／14 skipped，PG18.6 各 245 passed；API image build、8080／8091 smoke、10,314 layer 檔掃描、3 項 API 建置契約及 9 項 Web main 契約通過。Linux PG 留有 1 個 Pydantic alias warning，未隱藏。完整命令及限制見 [Step 11 交接](STEP11_API_MAIN_INTEGRATION.md)。本輪只建立本機 commit，未發布 GitHub 或操作 GCP；lw_app 正式寫入仍待 DML 審核。

## Step 18 API e2e 準備驗收｜2026-11-03

本輪新工作樹實際 PG18.6＋HTTPS：49 個驗收檢查、9 個退休／main 關閉檢查，以及 SQL 持久化／最小權限／Identity／清理通過；dev 合成指紋不變。完整 SQLite／工具回歸 259 passed／14 skipped，Web 契約 9 tests OK。Google IAM／Cloud Run／Cloud SQL 真實端對端仍待使用者操作，不能用本機 HMAC 模型代替。見 [交付與證據](STEP18_API_E2E_ACCEPTANCE.md)。

## PR #11 快照與 Direct VPC 補正驗收｜2026-11-03

來源批次時間／原始檔 SHA256／Plan 內容指紋及實際 v1 Revision Direct VPC annotations 已加入預檢。功能紅燈34項，修正後工具63 passed、完整回歸294 passed／14 skipped、本機PG18.6 E2E49項、退休清理9項、Web契約9項通過。唯讀匯出文件以本機gcloud替身驗證，未操作GCP；來源新鮮度與外部變更限制見 [補正紀錄](STEP18_API_E2E_ACCEPTANCE.md#pr-11-合併前補正快照來源與-direct-vpc)。

## PR #11 獨立複審修正驗收｜2026-11-03

修正 SQL PASS 誤印、非 superuser DBA 無法執行 dev 探測、權限核對缺口、退休殘留路由、Direct VPC 未知欄位／多容器及 00 接管既有 DB。紅燈 9 failed／65 passed 與 PG18.6 情境紀錄後修正；工具 74 passed、完整回歸 305 passed／14 skipped、PG18.6 模式全套 319 passed、PG18.6＋HTTPS 49 項及退休 9 項、SQL 負向情境、Web 契約 9 tests 通過，未操作 GCP。dev 的 PUBLIC CONNECT／TEMP 是否撤銷待使用者決定。見 [複審紀錄](STEP18_API_E2E_ACCEPTANCE.md#pr-11-獨立複審修正2026-11-03)。

定點修正：03 改為逐表白名單（總數相同的權限互換實測會誤判 PASS），00 分段並以 session 唯讀預設擋住 guard 失敗後的 CREATE DATABASE／標記（實測曾改寫既有未標記 DB）。紅燈 2 failed／74 passed 與 harness 兩處失敗後修正；工具 76 passed、PG18.6＋HTTPS 49 項、退休 9 項、SQL 負向情境通過。

## GCP-143 AI 隔離候選｜2026-11-07

`tests/ai/test_ai_runtime.py` 與既有 `test_model_eval*.py`：30 passed（0.40s）。新案例覆蓋預設停用、registered/CSRF、持久化額度、無效模型 JSON、候選編輯/人工確認、任務重送不重複或發獎勵、來源人物模擬與多模態傳輸契約。使用全新 SQLite＋傳輸替身，真實模型 API／Browser／PostgreSQL 均未驗收；Secret metadata 不等於 key 可用或免費額度。見 [AI 候選與授權條件](ai/GCP143_AI_CANDIDATE.md)。未部署、未修改雲端。

## 2026-11-08｜GCP-144 RC v3（候選，未部署）

修復交付包版本／Patch基準混用，37檔完整Patch與Parent增量各自重建Tree並綁精確Commit。兩次真實Gemini 3.5 Flash-Lite HTTP200（360 input／121 output tokens、費用null），Browser完成編輯／確認／重送／刷新，僅既有合成SQLite；Call2空任務，不將人工任務當AI輸出。完整API424 passed／28 skipped，精確Commit及各類原始日誌以v3 Manifest為準。Owner最新目標為受IAP保護Staging POC，不自行公開或部署。詳見[RC v3驗收](testing/GCP144_RC_ACCEPTANCE.md)。

## 2026-11-08｜公開核心增量（未提交、未部署）

只驗新增變更：API 5 passed（其中1項因收據metadata變更更新）、新Chromium 3 passed（UI2＋API成功hook1）；詳[公開完成矩陣](testing/PUBLIC_RELEASE_MATRIX.md)。Backend／Browser傳輸均明示測試替身，不代表真實劇場AI驗收。RC v3既有測試不重跑、不冒充本輪；新增Gemini呼叫0次，原核准2次已耗盡。圖片及聲音待Owner逐項核准，正式白名單保持空。

### Owner委任採用後的素材整合驗證

對新增整合再做必要驗證，未重跑原RC v3全套：API5 passed、受影響新Chromium3 passed；實際localhost HTTP畫面與8音檔解碼、手機無溢位、三次蛋圖淡入及壞圖fallback通過。3段原創程序BGM已重製並逐檔SHA相符。修正背景被後載CSS覆蓋、訪客按鈕換行及草稿音效應使用`/experiences/drafts`路徑。沒有新真實模型呼叫。

## 2026-11-09 Main 整合 Stage2 隔離回歸

[完整收據與範圍](testing/main-consolidation-stage2-2026-11-09/README.md)：SQLite 512 passed／17 PG-only skipped；隔離PG18.6模式529 passed；Node13 passed；Chromium39案例覆蓋（原跨日skip已補測PASS）；發布政策24 passed；真ffmpeg短／長音訊解碼PASS。僅測試契約／工具／文件變更，沒有更動產品限額或正式流量。Merge仍待CI隔離與Owner明確授權，未Build／部署。

## 2026-11-09｜最新 main 的 pool 清理／shutdown 隔離驗證

基底68102f2；新增18個合成案例，先重現8 failed，再修補為完整530 passed／17 PG skipped。獨立定點重跑18 passed。真PG／Cloud SQL／TLS／瀏覽器未驗。詳見[修補與驗證界線](testing/POOL_SHUTDOWN_REVIEW_20261109.md)。

## 2026-11-09 音訊／孵化生命週期增量

以 main 68102f2 為基準，實際前端 JS 的 Node 22 案：舊版 8 通過／14 失敗，修正後 22 通過；pytest wrapper 2 通過。修復 pending 播放取消、前後景清理、重試／重疊與重複 mount；18 採用素材 hash／FFmpeg 解碼通過。原生瀏覽器與人工聽審未在此版本執行，未部署。[完整範圍與證據](art/AUDIO_LIFECYCLE_20261109.md)。

合流後同版完整回歸：532 passed／17 PG skipped，另24項發布Mock通過；[合流範圍與未驗項](testing/CORE_AUDIO_INTEGRATION_20261109.md)。

## 2026-11-09 隔離 pool 生命週期後續

基於 66fd8d4，4 個新增合成案例先紅後綠；修補 Connector 重複清理、關閉後初始化與開啟後准入檢查。pool 定點 22 passed；完整 pytest 536 passed、17 PG skipped、13 既有 warnings。active borrower 不等待的語義保留，真 PG／Cloud SQL／Windows 未驗。詳見 [pool 審查](testing/POOL_SHUTDOWN_REVIEW_20261109.md)。未推送、部署或修改原工作樹。

同日 provider 責任移交延伸：4 個新增紅燈後，改為最後 opener 接手 Connector 清理，避免 connect/close 重疊且不等待網路。最新 pool 26 passed；完整 540 passed、17 PG skipped、13 既有 warnings（44.67 秒）。前述 536 是中間版本，不是最新候選結果。


### 2026-11-09 整合證據補充（取代上文「最新」的時間性敘述）

完整整合版離線回歸為 **549 passed、17 PG skipped、13 warnings**。上文540屬歷史pool階段結果。OSSANG先前專用PG18執行17必測全通過，但該次整體542 passed、2 failed、13 Node skipped，且早於最後整合；不能當成本head完整Windows回歸。新core在Windows實機記憶體載入的constructor及6個CLI拒絕probe已通過，僅證明fail-closed路徑，不是Windows全功能或ACL驗收。詳見 `CORE_SAFETY_INTEGRATION_20261109.md`（位於 docs/testing）。三線完整驗收仍未完成。

## 2026-11-12 · PR26 Soft Life 視覺候選

見 [視覺候選範圍與本輪結果](SOFTLIFE_VISUAL_CANDIDATE_20261112.md)。初次以 PR26 `804f3f4` 為基準，僅適配視覺與素材。該次 pytest 772 passed／87 skipped；Node 29 passed；CSS／JS 語法檢查通過。瀏覽器因環境 socket 限制未執行，沒有桌面／手機視覺驗收或上線宣稱。後續已獲 PR26 推送授權，接續基準與重跑結果見上方報告；無 merge、deploy、正式 DB 變更。

接續 `846f250d` 保留三個新提交後，Windows 隔離 pytest **779 passed／90 skipped／0 failed**、Node **58 passed**。完整新基準與瀏覽器檢查界線記於上述報告；歷史 772／29 不冒充本輪結果。

接續真實 Chromium 指定防呆 **23 passed**；六頁三寬度及圖片 fallback 共21畫面無水平溢出、pageerrors 0。完整瀏覽器套件、Safari及產品主觀驗收仍未完成。

## 2026-11-12 · main 發布測試 Step 3 修正（1a02a82）與開放人物 AI 模擬

依據：Cloud Build `3be00bba-539c-41fc-ad76-0869e1e64744`（`1a02a82`）Step 3 SQLite 輪 2 failed／785 passed／114 skipped／1 xfailed，PostgreSQL 輪沒有執行。修正內容見 [EVOLUTION](EVOLUTION.md) 同日條目。

本機環境：Python 3.12.15＋`requirements.api-test.lock`（61 套件逐一相同）；Node 24.20.0（本機）；Cloud Build 會用固定的 24.22.2。PostgreSQL 18.6 可攜版、cluster_name 與 Cloud Build 相同、`scripts/pg_test_bootstrap.py` 初始化。對照組是 main `da161c3` 原樣。

| 項目 | 修正後 | main 原樣 |
|---|---|---|
| 兩項原失敗分別執行 | 各 1 passed | 各 1 failed（KeyError `LIFEWORLD_NODE`；422 `simulation_not_released`） |
| Step 1 發布安全測試（`deploy/tests/test_release.py`） | 24 OK | — |
| 建置設定測試（`tests/test_api_build_config.py`＋`deploy/tests/test_web_main.py`） | 14 passed；新增兩項修正前 failed | — |
| 模擬／撤回來源／前端相關（5 個檔） | 32 passed；撤回來源兩項在拿掉過濾後 failed（突變檢查） | — |
| 完整 SQLite（`pytest tests`，有 Node） | **806 passed／0 failed**／99 skipped／1 xfailed | 801 passed／1 failed／99 skipped／1 xfailed |
| 完整 PostgreSQL（`LIFEWORLD_TEST_BACKEND=postgresql`） | 707 passed／**116 failed**／82 skipped／1 xfailed | 702 passed／117 failed／82 skipped／1 xfailed |

PostgreSQL 輪的 116 項失敗在 main 原樣上同樣存在（差異只有已修正的模擬測試），不是本次修改造成；Cloud Build 過去因 SQLite 輪先失敗而沒有跑到。主因是 `scripts/pg_test_bootstrap.py` 只建立 STEP10 核心草稿結構，程式需要的 010／011 資料表（`person_basic_details`、`person_employments`、`data_consents`、`subject_experiences`、`relationship_memory_preferences` 等）不存在。這一輪**沒有修正**，Cloud Build 的測試資料庫要套用哪些 migration 待決定。

NOT RUN：Cloud Build 重新建置（觸發條件只有推到 main）、Cloud Run 發布（唯讀預檢目前回 `RELEASE_BLOCKED: API runtime differs from production`）、真實模型呼叫。

## 2026-11-12 · Step 3 PostgreSQL 測試庫改用 alpha 結構（010＋011）

依《表規格與擬真資料交接》v1.1：e2e／alpha 同一套 010（42 表），011 是生日／任職四表；`relationship_features`、`relationship_memory_preferences` 這一輪 PostgreSQL 不建。Step 3 的合成 PostgreSQL 改由 alpha 010 唯讀結構快照建表，套 011 審查稿（只去掉環境關卡），Runtime 權限鏡像 alpha 的 `lw_alpha_app`，011 四表沿用 e2e 已執行的最小權限，另列一項 alpha 待套用權限（刪除已存草稿）。PostgreSQL 測試使用 `link_table`。

剩下 17 項依 Jerry 核准的建議處理：只能在 SQLite 執行的寫法改成兩種資料庫都能跑（3）、改用欄名讀資料列（4）、目錄檢查改核對 alpha 010＋011（1）、JSON 欄位改比對內容（2）、關係記憶在 PostgreSQL 改驗證功能關閉且不寫入（5）、刪除草稿依 alpha 待套用權限驗證（2）。

| 項目（本機 PostgreSQL 18.6、Python 3.12.15、Node 24.20.0） | 結果 |
|---|---|
| 完整 PostgreSQL | **826 passed／0 failed**／82 skipped／1 xfailed（改前 116 failed） |
| 完整 SQLite | **809 passed／0 failed**／99 skipped／1 xfailed |
| 測試庫結構與權限（`tests/test_pg_test_schema.py`） | 3 passed；實作前 3 failed |

NOT RUN：Cloud Build、Cloud Run 部署、真實 alpha 的 011 與權限套用。

## 2026-11-12 · release.py 改為發布 alpha

`deploy/tests/test_release.py`：30 OK（新增只接受 alpha、範本漂移不再阻擋、部署參數照正式設定、dev 正式設定在部署前拒絕、候選設定不一致不切流量；修改前 6 項錯誤）。`tests/test_api_build_config.py`＋`deploy/tests/test_web_main.py`：14 passed。唯讀預檢對真實服務：新版 `PREFLIGHT_OK`（main 的舊版 `RELEASE_BLOCKED`）；以真實正式 revision 乾跑部署參數，與手動部署 `lw-api-main-alpha-11122230` 的設定一致。NOT RUN：經 main 觸發的實際 Step 8。

## 2026-11-12 · web 發布允許公開存取

`deploy/tests/test_release.py`：32 OK（新增 web 公開仍可發布、API 公開在部署前拒絕；修改前 web 那一項錯誤）。`tests/test_api_build_config.py`＋`deploy/tests/test_web_main.py`：14 passed。唯讀預檢 api、web 都是 `PREFLIGHT_OK`。NOT RUN：經 main 觸發的 web 實際發布。


## 手機導覽、上手衡量與每週任務

本輪日期盤點直接修改 43 個測試函式及 8 個既有共用函式。共用函式的呼叫案例一併改用相對日期。下列為直接變更清單。

- [test_connections.py](../browser_tests/test_connections.py)
  - `seed_stories`
- [test_draft_ai_consent_ui.py](../browser_tests/test_draft_ai_consent_ui.py)
  - `review`
  - `test_step1_ai_intent_uses_existing_review_consent_not_early_provider`
- [test_draft_basic_ui.py](../browser_tests/test_draft_basic_ui.py)
  - `record`
- [test_draft_review.py](../browser_tests/test_draft_review.py)
  - `test_review_summary_tasks_survive_save_reload_and_confirm`
  - `test_review_save_failure_keeps_inputs_and_source_recheck_survives_reload`
  - `test_saving_unreviewed_summary_does_not_silently_accept_missing_source_hash`
  - `test_two_person_review_candidates_are_checked_independently_before_confirm`
  - `test_raw_candidate_recheck_and_missing_evidence_do_not_guess_or_write_early`
  - `test_existing_person_preview_shows_prior_facts_without_overwriting_them`
  - `test_candidate_person_version_conflict_keeps_review_and_does_not_write`
  - `test_step3_manual_supplement_to_review_confirm_without_seeded_candidates`
  - `test_step3_unadded_input_is_protected_and_local_draft_restores_both_stages`
  - `test_step3_compact_picker_has_explicit_role_and_keeps_plain_diary_path`
- [test_early_validation.py](../browser_tests/test_early_validation.py)
  - `test_goal_period_early_warning_and_explicit_omit_keeps_values`
  - `test_backend_range_rejection_guides_step2_and_preserves_summary`
  - `test_goal_switch_reload_and_date_change_revalidate`
  - `test_two_goals_keep_independent_quantities`
  - `test_goal_period_uses_goal_timezone_at_real_ui_boundary`
  - `test_server_race_rejection_always_has_visible_return_to_step2`
- [test_experience_four_steps.py](../browser_tests/test_experience_four_steps.py)
  - `test_pending_four_steps_and_choices`
  - `test_guest_diary_and_failure_preserves_input`
  - `test_cancel_pending_person_leaves_no_orphan`
  - `test_goal_quantity_and_media_survive_steps`
- [test_experience_people_picker.py](../browser_tests/test_experience_people_picker.py)
  - `record`
  - `test_existing_participation_and_same_person_mention_both_survive_edit`
- [test_flow_wireframe.py](../browser_tests/test_flow_wireframe.py)
  - `test_full_wireframe_goal_record_people_and_night`
  - `test_history_survives_next_challenge_and_cancelled_extension`
  - `test_followup_task_can_be_selected_by_a_later_record`
- [test_gate_a_evidence.py](../browser_tests/test_gate_a_evidence.py)
  - `test_gate_a_full_flow_video_and_readback`
- [test_goal_flow.py](../browser_tests/test_goal_flow.py)
  - `fill_wizard`
  - `test_wizard_survives_refresh_and_cancel`
- [test_integration_person_details.py](../browser_tests/test_integration_person_details.py)
  - `seed`
  - `test_saved_draft_delete_only_clears_its_media_scope`
  - `test_saved_multi_person_draft_roundtrip_and_confirm_do_not_drop_targets`
  - `test_manual_summary_survives_return_and_requires_review_when_raw_changes`
  - `test_unsaved_summary_does_not_leak_into_another_draft`
  - `test_two_pending_people_can_be_added_with_independent_roles_before_confirm`
  - `test_partial_multi_person_local_draft_survives_leaving_and_new_page`
  - `test_mobile_record_focus_has_explicit_exit_and_restores_navigation`
  - `test_pending_person_capacity_refuses_extra_without_losing_existing_names`
  - `test_step4_relationship_preview_is_read_only_and_keeps_people_separate`
  - `test_person_preview_long_source_scrolls_without_moving_footer`
  - `test_person_review_is_unique_and_resets_only_after_relationship_change`
  - `test_new_draft_revision_keeps_edited_goal_quantity_in_summary_and_confirm`
- [test_journey.py](../browser_tests/test_journey.py)
  - `test_complete_browser_journey_with_upgrade_preserves_selected_goal_and_contribution`
  - `test_out_of_period_credit_shows_error_and_can_save_without_credit`
- [test_moment_integration.py](../browser_tests/test_moment_integration.py)
  - `start`
  - `test_moment_tabs_keep_text_media_and_time_feedback`
  - `test_category_change_preserves_visible_unadded_input_and_can_add_next`
- [test_people.py](../browser_tests/test_people.py)
  - `seed`

固定時鐘涵蓋 `test_public_alpha_ui.py`、`test_lw_pwa_baseline.py`、Google transition 與 RC 專用測試服務，以及原型既有 `demoTime` 的日曆案例。跨日測試 `test_expiry_extend_and_apply_pending_in_real_browser` 繼續使用 `clock_server` 的可推進時鐘。原型完整旅程新增 Playwright 固定時間。

剩餘固定值用於人工輸入的歷史任職資料、原型歷史經歷、攔截回傳的合成 AI 收據與證據路徑。靜態盤點未發現其他日期依賴未凍結正式 App 測試服務的案例。

本輪驗證結果

- 指定非瀏覽器 pytest 命令在 asyncio 喚醒 socket 遇到沙盒限制。使用儲存庫外的 OS pipe 相容層執行同一套件，846 passed／0 failed／96 skipped／1 xfailed。最後再跑上手事件與目標儀表板，11 passed／0 failed。
- `node --test tests/frontend_{today,onboarding,audio_lifecycle}.cjs`，3 個測試檔通過。
- `PYTHONPATH=tests` 收集 368 個瀏覽器案例。執行 `browser_tests/test_today.py` 時 Chromium 啟動遭沙盒拒絕，1 個環境 ERROR，實際畫面與跨日流程為 NOT RUN。
- 實際訪客的上手中位數及完成率待量測。

### Chromium 失敗案例定向修復

- 修復前重跑原定五案，1 passed／4 failed。AI 停用案當輪通過，另以舊助手重試五次也通過。Google 在訪客身分回讀前打開對話框，首頁在世界快照失敗後未呈現 Lumi 與重試，Alpha 手機及桌面在配額階段未等到匿名入口。
- 修復後原定五案 5 passed／0 failed。最終合併重跑原定五案及九個相鄰案例，14 passed／0 failed／0 skipped。包含原有「今天」首屏、八次點擊、頂欄高度及快速確認重送驗證。未重跑完整套件。

```bash
LIFEWORLD_TEST_CLOCK_FILE=/tmp/lw-browser.4zHOiu/clock \
LIFEWORLD_TEST_URL=http://127.0.0.1:8001 PYTHONPATH=/tmp/lw-pytest-wakeup:tests \
  .venv/bin/python -m pytest \
    browser_tests/test_draft_ai_consent_ui.py::test_unavailable_capability_keeps_manual_and_does_not_call_provider \
    browser_tests/test_google_world_transition.py::test_cancel_and_unknown_login_preserve_guest \
    browser_tests/test_home_habits.py::test_home_error_keeps_lumi_and_retry \
    browser_tests/test_public_alpha_ui.py::test_alpha_real_browser_goal_record_refresh_and_quota \
    'browser_tests/test_draft_ai_consent_ui.py::test_manual_default_first_consent_cancel_and_reuse_keep_candidate_editable[390]' \
    browser_tests/test_draft_ai_consent_ui.py::test_revoke_is_real_and_next_selection_requires_consent_again \
    browser_tests/test_draft_ai_consent_ui.py::test_provider_failure_preserves_manual_and_failure_receipts \
    'browser_tests/test_google_world_transition.py::test_existing_world_switch_and_local_cleanup_are_owner_scoped[False]' \
    'browser_tests/test_home_habits.py::test_home_rows_and_context[390]' \
    browser_tests/test_public_alpha_ui.py::test_alpha_guest_primary_entry_needs_no_registration \
    browser_tests/test_today.py \
    -q --tb=short -p no:cacheprovider
```
