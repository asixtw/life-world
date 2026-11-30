# 本機 API

本輪新增：`GET /api/media/capabilities` 及 `POST /api/media/recognize`，提供無副作用的辨識候選介面；需要 session／CSRF，預設服務未設定時回 503。素材不另存在伺服器，完整欄位、限制與錯誤見[素材整合契約](team/MEDIA_COMPONENT_CONTRACT.md)。

人物標記介面於 2026-10-29 改稱「星標」；`followed`／`followed_only` API 欄位與既有排序語意保持相容，沒有通知對方或追蹤動態能力。

### 經歷四步候選：待新增人物（未部署）

`DraftCreate.story`／`DraftEdit.story`／`Confirm.story` 向後相容增加可選 `pending_person`：
`{"name":"小安","relation":"participant|interaction|mention","start":2}`。
`start` 只在原文提及時必須指定，按 Unicode 字元對應原文；name 1–100 字，最多一位待新增人物，不依同名合併。
草稿只保存候選 JSON，不建人物；Confirm 必須 `story_reviewed=true`，在原確認交易建立人物與來源、經歷、任務、進度及獎勵；重送相同 request_id 回同收據。Guest 拒絕人物操作。更正既有故事的 API 不接受待新增人物，避免繞過最終確認。
`GET /connections?involvement=participant` 只列已審閱且具有參與者的故事；`mention` 僅已配對提及；`legacy` 僅有舊主要人物線索而尚未核對者。原始紀錄始終留在 `/state.experiences`。

[本輪狀態、限制與證據](experience/2026-11-10/README.md)

## v0.4 單一目標與習慣

2026-10-29 增量：`schedules[]` 可選 `title`（名稱更正）、`per_occurrence`（正數用量字串）、`expected_effective_from`（畫面確認的 ISO 生效日）。單位及行動 ID 不可更換；省略新增欄位維持原值。

用量依固定目標時區隔天生效，需有明天起的安排。同日最後確認值覆蓋明日版本，回顧保留前後快照；衍生 `target` 按日期量加總，舊明確總量不變，不寫貢獻／獎勵。回傳 `actions[].quantity_versions[]`，含 `effective_from`、`quantity`、`created_at`；`per_occurrence` 為目標今天適用量，可能不同於明日量。未定起日舊標準以 `0001-01-01` 標記，畫面稱「原始標準」，不宣稱真實起日。日曆回傳新增 `planned_quantities`，鍵為已安排 action ID，值為該日用量字串。

無後續執行日期回 `422 no_future_occurrence`；`expected_effective_from` 與伺服器隔天不符回 `409 effective_date_changed`，須重新核對；版本衝突仍 `409 revision_conflict`。前端會帶生效日，新呼叫端應同樣提供以防跨午夜誤認。[驗收](HABIT_WIREFRAME_ACCEPTANCE.md)。

新建 `POST /api/goals` 必須提供 `deadline`（當地 ISO 日期）與恰好三筆 `actions`。每筆有 `title`、`dates`（至少一個不重複的期間內日期），`per_occurrence` 預設 `"1"`、`unit` 預設 `"次"`，`cycle` 為 `month`／`week`；`weekdays` 保存星期快選。舊 `target`／`level` 可保留，新介面不要求總量或養分等級。無 `target` 時依每次量 × 安排天數計算顯示總量，絕不寫成已完成。

| 方法 | 路徑 | 契約與用途 |
|---|---|---|
| GET | `/api/goals/{id}` | 回傳 `start_date`、`deadline`、固定 `schedule_timezone`、目標時區 `today`、`revision`、`allowed_actions`、習慣日期、回顧及待處理貢獻 |
| GET | `/api/goals/{id}/calendar?start=…&end=…` | 查詢目標期間內最多 367 個含首尾日期；預設實際一個月，不固定 28 天 |
| POST | `/api/goals/{id}/review` | `request_id`、`expected_revision`、真正布林 `confirmed:true`、`decision`、選填 `reflection`；決策為 `end`／`extend`／`setup`／`schedule` |
| POST | `/api/goals/{id}/pending/{pending_id}/accept` | `request_id`、`expected_revision`、正數 `quantity`、真正布林 `confirmed:true`；逐筆採計，不重新發獎 |
| POST | `/api/goals/{id}/complete` | 沿用佐證與明確成果確認；新式目標另必須帶 `expected_revision`，舊目標與舊成功請求保留相容 |

除 `end` 外，回顧需提供三筆 `schedules`，各為 `action_id`、`dates`、`weekdays`、`cycle`；`extend`／`setup` 必選 `deadline`。`schedule` 不可改截止日。過去安排由後端保留，不接受改寫；延長的新截止日須晚於原日且不早於今天。固定挑戰時區不隨個人時區更動。

公開狀態：`active`、`awaiting_review`、`needs_setup`、`completed`、`ended`。SQLite 原 `status` 的 active／completed 約束保持相容，結束以 `ended_at`／`end_reason` 記錄；所有 App 查詢統一轉為公開生命週期。`end_reason` 為 `early_end`／`expired`。

到期或待補設定時，經歷確認仍產生一次正常獎勵，貢獻進 `pending_contributions`；其狀態為 `pending`／`accepted`／`unapplied`，保留原數量與採計量。目標結束／完成後未採計項目標記 `unapplied`；逐筆採計須處於進行中，發生日期也必須在目標期間。

2026-11-02 日期邊界修正：進行中目標的經歷貢獻，在 `/drafts/{id}/confirm` 交易內依目標固定 `schedule_timezone` 將 `occurred_at` 轉為日期，檢查 `start_date ≤ 日期 ≤ deadline`（含首尾日）。期外回 422／`contribution_out_of_range`，整筆確認回滾，原草稿保留；使用者可移除貢獻後保存同一段經歷，不自動刪除或改寫投入。沒有貢獻的舊經歷不受此採計限制。待回顧／待補設定仍保存待處理貢獻，不直接累計；延長後採計沿用逐筆日期檢查。進行中目標若缺必要期間／時區則回 409／`goal_setup_required`，不猜測標準。詳細驗證見[日期採計驗收](GOAL_RANGE_ACCEPTANCE.md)。

新目標有未結束目標時回 `409 open_goal_exists`；版本衝突為 `409 revision_conflict`，新成果確認缺版本為 `422 revision_required`。相同成功請求先回既有回執；不因後來到期或結束重建資料。新建立表單與 API 呼叫端須一起更新，不能再送沒有截止日的舊建立格式。完整可執行契約見 [OpenAPI](openapi.json)。

## v0.3 交會 API

草稿／確認新增選填 `story`，包含標題、多位參與者（`person_id`／`interacted`）及原文提及（`name`／`start`／`end`／選填人工 `person_id`）。正式確認另需 `story_reviewed: true`；位置按 Unicode 字元而非 UTF-16 計算。省略新欄位維持舊確認去重指紋。

| 方法 | 路徑 | 用途 |
|---|---|---|
| GET | `/api/connections` | 同帳號、人物焦點、角色分流、時間排序與分頁 |
| GET | `/api/connections/stories/{id}` | 原文、摘要、參與、提及；`manage=true` 為本人管理模式 |
| PUT | `/api/connections/stories/{id}/people` | 人工確認／更正角色，不重發積分 |
| POST | `/api/connections/mentions/{id}/match` | 人工配對、取消或拒絕，不改參與身分 |
| POST | `/api/connections/stories/{id}/availability` | 撤回／恢復探索展示，不刪原文 |

寫入攜帶 `request_id`、`expected_revision`，角色及身分核對另需 `confirmed: true`。舊版本或同 key 不同內容回 409，無效片段回 422，不可存取或已撤回的探索來源回 404。完整邊界見 [CONNECTIONS](CONNECTIONS.md)，實際 schema 見 [openapi.json](openapi.json)。

## 既有 API

完整 schema 與錯誤型別以 `openapi.json` 為準。API prefix 為 `/api`。

| 方法 | 路徑 | 用途 |
|---|---|---|
| GET | `/health` | 狀態及本機模式 |
| POST | `/auth/guest` | 開始／恢復目前 guest session。選填 query `timezone` 僅用於新訪客，缺值或無效時使用 `Asia/Taipei` |
| GET | `/auth/me` | owner、身份、Bio、Lumi 狀態與 CSRF |
| PUT | `/profile` | 保存稱呼、可為空字串的 Bio、IANA 時區 |
| POST | `/auth/claim` | guest 以本機帳號密碼升級，不改 owner |
| POST | `/auth/login` | 本機帳號登入；訪客衝突需顯式處理 |
| POST | `/auth/logout` | 撤銷 session |
| GET | `/state` | 世界資料。`today_done_action_ids` 依帳號時區列出今日已採計的習慣；`experiences[].contributions` 列出每筆經歷已採計的十進位數量；`streak.repairable_streaks` 列出各漏記日補回後的連續天數 |
| POST | `/goals` | 確認建立目標、三行動與首次 Lumi |
| GET | `/goals/{id}` | 目標、Decimal 累計及佐證清單 |
| GET | `/goals/{id}/calendar` | 依目標固定時區與實際日期查詢安排，參數見 v0.4 契約 |
| POST | `/experiences/drafts` | 保存原始記錄與選填關聯 |
| GET | `/drafts/{id}` | 回讀草稿及 revision |
| PUT | `/drafts/{id}` | 帶 expected_revision 修改未確認草稿 |
| POST | `/drafts/{id}/suggest` | 本機手動整理候選，不直接套用或計分 |
| POST | `/drafts/{id}/confirm` | 人工確認，一次提交經歷／貢獻／任務／積分 |
| POST | `/people` | 建立人物，需 registered |
| PATCH | `/tasks/{id}` | 勾選待辦，不增加貢獻或積分 |
| POST | `/goals/{id}/evidence` | multipart 欄位 `file`，接受 PNG／JPEG，成功回 201 及佐證資料 |
| GET | `/evidence/{id}` | 通過 owner 驗證的圖片內容 |
| POST | `/goals/{id}/complete` | 引用證據並明確手動確認成果 |
| POST | `/notes` | 保存私人筆記，最簡輸入 `{ "content": "正文" }` |
| PATCH | `/notes/{note_id}` | 更新正文與選填標題，成功回 200 及更新後的筆記 |
| DELETE | `/notes/{note_id}` | 同一交易刪除私人筆記及其來源關聯，成功回 204 |

目標佐證上限沿用 `DemoPolicy.max_upload_bytes`（預設 5 MiB），multipart 請求額外容許 64 KiB 包裝開銷，並限制已知長度及串流總量。Public Alpha 的佐證與辨識採用各自的 multipart 上限。瀏覽器傳送長邊最多 1,600 px、最多 500 KiB 的 JPEG。經歷辨識沿用 `/api/media/capabilities` 的服務上限。

## 認證

Cookie `lw_session` 為 HttpOnly。先呼叫 guest 或 login，再以回傳 `csrf_token` 送出 `X-CSRF-Token`。每次升級／登入可能輪替 cookie 與 CSRF，前端必須更新。正式資料端點不接受前端 owner ID。

## 確認經歷

```json
{
  "request_id": "穩定且同一提交重試沿用的代碼",
  "expected_revision": 1,
  "summary": "由使用者確認的摘要",
  "person_id": null,
  "contributions": [{"action_id": "目前目標的一項行動 ID", "quantity": "0.5"}],
  "tasks": ["下一次想做的事"]
}
```

積分由開發 policy 產生，不接受前端傳分數；原始文字取自草稿，不由摘要覆寫。`occurred_at` 於草稿保存時驗證帶時區且不在未來，過去日期不設回溯期限。`created_at` 為伺服器確認時間。

## 主要錯誤

一致格式：`{"error":{"code":"revision_conflict","message":"草稿已有新版，請重新核對。"}}`。

- 401：無／失效 session、登入憑證不符。
- 403：CSRF／Origin 拒絕、訪客人物操作需升級。
- 404：資料不存在或不屬目前 owner，不洩漏他人資料。
- 409：既有帳號的首次設定需完成 Bio、首目標尚未建立、revision／idempotency 衝突、已確認、訪客世界衝突、未決政策。
- 413：圖片大小超過 policy。
- 415：媒體格式不符或損毀。
- 422：欄位、日期、小數、行動歸屬、佐證／人工確認條件不符。
- 503：整理 provider 失敗，仍可用手動確認。
- 500：操作完整回滾，沒有成功回執；請沿用同一提交 ID 重試。

參考實作方式：[FastAPI Testing](https://fastapi.tiangolo.com/tutorial/testing/)、[Request Files](https://fastapi.tiangolo.com/tutorial/request-files/)。


## v0.2：人物 360 與互動來源

- `GET /api/people`：共用星圖／收藏冊查詢，支援 q、category、followed_only、sort、limit／offset。排序 priority 依星標人物、進行中目標、最近互動、名稱／ID；含已確認的維度標籤搜尋。
- `PATCH /api/people/{id}`：expected_revision 加欲更新的 name／roles／tags／category／followed／notes／common_context；舊 role 字串仍回傳以相容初版。
- `GET /api/people/{id}/overview`：person、stats、四組 facts、fact_history、interactions、goals、tasks、connections、notes。
- `GET /api/people/{id}/interactions`：可用 kind 篩選 in_person／call／message／other／unknown。
- `POST /api/people/{id}/facts`：request_id、dimension、value、description、evidence_type、source_experience_ids、confirmed=true，可指定 conflicts_with。來源必須是可存取且與該人物相關的已確認經歷。
- `GET /api/people/{id}/facts/{fact_id}/evidence`：回傳人物資訊及原文、摘要、發生時間、證據類型。
- `POST /api/people/{id}/facts/{fact_id}/resolve`：expected_revision；明確採用這項資訊，其他同組衝突保留為 archived。
- `POST /api/people/{id}/facts/{fact_id}/sources/revoke`：expected_revision、experience_id；撤回此項資訊的來源引用，保留原始經歷；沒有有效來源時資訊不列為已知。
- `POST /api/people/{id}/goals`：request_id、goal_id、label；手動關聯不宣稱對方已承諾合作。
- `POST /api/people/{id}/connections`：request_id、other_person_id、label、source_experience_ids；明確建立共同關係，不自動推論。
- `PATCH /api/interactions/{id}`：expected_revision、kind；分類不改積分。
- `POST /api/interactions/{id}/merge`：request_id、expected_revision、source_event_ids；保留主要事件日期與類型，多筆原經歷不刪除，積分不重算。

經歷 Confirm 增加 interaction_type（預設 unknown）、interaction_event_id（關聯同一次互動）、person_updates（只有 selected=true 才更新的四維度候選）。人物資訊、互動、經歷與積分共用交易及 owner 驗證；舊請求的預設欄位不改動原去重指紋。

`POST /api/notes` 的 `content` 為 1–20000 字的非空白正文，可選填 `person_id`。省略 `kind` 時沿用既有 `preparation` 分類，省略 `title` 時保存為空字串。舊呼叫仍可提供 `kind`、`title` 和 `source_experience_ids`，後端驗證人物與來源權限。`GET /api/state` 的 `notes` 包含目前帳號的全部私人筆記，人物總覽中的 `notes` 只列該人物。正式人物設定仍以既有回執識別。保存筆記不呼叫經歷確認或記帳。

`PATCH /api/notes/{note_id}` 必須提供去除首尾空白後為 1–20,000 字元的 `content`。可提供最多 160 字元的 `title`，省略則保留原值，空字串則清除標題。Public Alpha 的筆記新增與編輯 JSON 請求上限為 256 KiB，容納多位元組字元及 JSON 跳脫。`PATCH` 與 `DELETE` 都需要有效 session 和 CSRF，其他帳號、找不到的筆記及有正式人物設定回執的版本一律回相同的 404。刪除筆記只移除其來源關聯，保留來源經歷。

## Goal Dashboard（2026-11-03）

新增唯讀 `GET /api/goals/{goal_id}/dashboard`，同一owner快照彙整三習慣、目標時區今日安排、關聯任務／草稿／待採計與七日正式採計經歷。事件按發生日去重，不修改任何帳本。[欄位與口徑](GOAL_DASHBOARD.md)。

Goal Detail v0.2：`habits`新增 `scheduledDayCount`（舊日期未知為null）、`nextScheduledDate`（active目標今天起最近安排，無則null）、`scheduleDates`及`quantityVersions`。其餘既有去重、時區、權限與唯讀口徑不變。

HabitScheduleDisclosure v0.3沿用calendar端點，每次明確請求當月與目標期間的交集；`planned_quantities[actionId]` 是單日期望量，不是完成量。前端新增日期與必填時間欄位，但寫入仍只提交既有`occurred_at`，不新增公開API欄位。[驗收](HABIT_SCHEDULE_ACCEPTANCE.md)。

## 公開核心候選｜2026-11-08（未部署）

2026-11-30 PR #30 預設暫停真人第一人稱模擬。`POST /api/people/{person_id}/simulation` 對已通過輸入與權限檢查的請求，在讀取人物來源、預留費用及呼叫模型前回傳 `503`，錯誤代碼為 `person_simulation_disabled`。只有後端旗標 `LIFEWORLD_PERSON_SIMULATION_ENABLED=true` 才會進入以下既有流程。通用 AI 設定與真人模擬旗標各自獨立。

`POST /api/people/{person_id}/simulation` 仍需registered Owner、Session／CSRF及明確`consent:true`；`fact_ids`為1–10項本人已確認且仍有來源的資訊，`message`1–2000字。新增選填`history`最多6段，每段`{speaker:"user"|"simulation",text:1–1000字}`，不接受system角色。所有歷史皆未查證的模擬內容，不是事實來源；完整請求仍受AI輸入byte上限。

後端每次由有效來源重算User／Person／Relationship／Context提示及有限Behavior；內部雙端標籤不回傳一般人物卡。回應保留utterance／provider／model／request_id／applied=false，另帶`behavior`（action=ask_question|share_context|acknowledge、tone=supportive、reason_codes、simulation=true）、`behavior_source=rules`、`source_experience_ids`、`uncertainty=simulation_not_prediction`。Provider替身notice不得覆蓋成真實AI。未啟用回503、Guest403、來源不存在／撤回422、跨Owner拒絕；不寫人物事實、經歷、進度或獎勵。

`ai_result_v1`私有收據新增Provider／Model／可為null的Provider Request ID；Token用量與未知成本null不變，不存來源／輸出全文。這些候選變更不代表Staging API已部署。

## 2026-11-10 Google世界轉換契約（修復候選，未部署）

`upgrade`保留來源Owner；`login`只登入既有Google映射，未知映射404 `google_world_not_found`，不建立新世界。Guest切換不同Owner需明確`discard_guest=true`，成功提交後才啟動既有14天待清除；同Owner不建立待清除紀錄。

新增 `POST /api/auth/external/status`，輸入`{challenge_id}`，同源／當前Session／CSRF驗證。已提交時回`{status:"committed",mode,source_owner_id,owner_id,guest_abandoned}`；未提交回`{status:"not_committed",owner_id,expired}`。只核對既有收據與owner交易鎖，不重送交換或新增清除。不同Session／Owner無權查詢。完整邊界及驗收見[修復包](auth/google-world-transition-2026-11-10/README.md)。

## 上手埋點

- `POST /api/onboarding/events` 回傳 `204`。接收 UUID 格式的 `session_id` 及 `event`（`landing`、`start`、`first_confirmed`）。僅 `first_confirmed` 需要非負整數 `elapsed_ms`。`landing` 可在訪客建立前送出，後兩步使用同來源 Cookie 與 CSRF。每個瀏覽器工作階段的各事件只保存第一次。
- `GET /api/onboarding/summary` 需有有效工作階段。回傳 `landing`、`start`、`first_confirmed` 計數、`median_elapsed_ms` 和 `completion_rate`。完成率以所有收到的落地事件為分母，包含落地後離開者。缺乏樣本的數值為 `null`。
- 事件儲存在服務的 `data_dir/onboarding-metrics/`。標準輸出保留事件、時間和可用的耗時。本機摘要只涵蓋同一資料目錄接收的事件。留存與清除政策待定。
- 目標 Dashboard 新增 `weeklyTasks`（`confirmed`、`scheduled`）。以目標時區週一至週日的實際排程為準，每個週排程習慣的同一安排日最多計一次已採計的確認。沒有週排程習慣時回傳 `null`。
