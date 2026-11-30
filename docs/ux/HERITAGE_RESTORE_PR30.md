# PR #30｜還原 Life World 的互動與情感細節

Boyi 於 2026-11-29 指出三次輕觸誕生消失，以及按鈕、登入和登出反應慢。Boyi 後續實測 `pr30-preview`，要求目標蛋誕生成為獨立、精緻的主畫面。設計依據是[共同產品指引](../PRODUCT_GUIDE.md)的「努力應被看見」和 [U-01](../context/LATEST_PRODUCT_DECISIONS_2026-10-27.md)的先立目標、再迎接 Lumi。

## 私人筆記整併

Boyi 於 2026-11-30 確認將產品的私人筆記及舊人物劇場介面整併。首頁保留原有待辦與交會入口，紀錄頁的「新的經歷」維持主要操作。「私人筆記」是紀錄頁的次要連結，與帳號選單共用 `#private-notes`，列出帳號內含人物關聯及未關聯的筆記。人物卡開啟同一畫面，依人物篩選清單，保存時自動帶入該人物，並可返回原本的人物分頁。

正文是唯一必填欄位。`#notes`、帶人物的 `#notes?person={id}` 和 `#theater/{id}` 都轉至 `#private-notes` 的對應範圍。舊用途參數不影響開啟結果。無效人物顯示原因及「返回關係」。舊筆記保留標題、本文、來源及人物關聯，人物設定仍由原有回執辨識。後端真人第一人稱模擬預設回傳 `503 person_simulation_disabled`。既有模擬程式保留給日後評估，這次的產品介面只有私人筆記。實測結果與測試調整理由見[本輪驗收](../ACCEPTANCE.md#2026-11-30-pr-30-私人筆記整併)。

私人筆記 P0 加入三個本機寫作提示及已保存卡片的編輯、刪除。刪除須再次確認，並清除筆記的來源關聯。人物卡仍開啟同一頁，標示人物姓名。Boyi 將以筆記提出下一個目標建議的功能延後至後續產品評估。照片傳輸與私人筆記 P0 的本機證據見[驗收紀錄](../ACCEPTANCE.md#2026-11-30-pr-30-照片上傳與私人筆記-p0)。

## 獨立誕生主畫面

- **main（`75f2a79`）**：`goals.js` 在首次目標保存後導向 `#birth`，`app.js` 在 `index.html` 的共用 `#app` 容器中分別渲染 `#birth` 和 `#world`。`birth.js` 與 `birth.css` 提供一個獨立英雄區，連續輕觸三次後揭曉 Lumi，再由使用者按連結進世界。共用外殼當時仍保留頁首與主導覽。
- **PR #30 的首頁內嵌版**：為了減少首次確認的點擊數，[MLP P0 原規格](UX_REDESIGN_MLP_P0.md)把孵化合併到首頁。訪客精靈送出後直接進 `#world`，`TodayUI` 在房間卡片中渲染蛋，舊目標精靈仍走 `#birth`。恢復三下互動後，首頁卡片仍與待辦、習慣和導覽並存。
- **這次恢復的儀式**：兩種首個目標精靈都在保存成功後導向 `#birth`。伺服器確認已有目標且裝置上有未走完的孵化進度時，世界連結及其他站內入口都回到同一主舞台。全視窗的奶油米光暈集中呈現 design-v1 的四個蛋殼圖層、三段進度和 3D Lumi。前兩下分別播放 `egg-fine` 與 `egg-deep`，第三下開殼、亮起光暈與粒子後播放 `first-hatch`。每下鎖定 650ms，減少動態時縮為 250ms。舞台沿用世界 BGM 場景。
- **接續與進世界**：沿用各 Owner 的本機進度鍵與既有完成標記。開殼動畫未結束時重整會回到第二道裂痕，揭曉後重整則顯示 Lumi 和進入按鈕。按「走進我的世界」才寫入 `done` 並載入今日習慣、快速確認與紀錄入口。訪客保存說明移到進世界後顯示。沒有本機待續標記的既有世界可直接開啟。
- **驗收調整**：`test_onboarding.py` 把蛋、迎接文案與訪客提示改在各自畫面檢查，保留日常主頁原有驗收。`test_today.py` 把「走進我的世界」算入首次確認，共 11 次操作，沿用 60 秒、三個習慣首屏、寫入次數與冪等斷言。`test_birth_interaction.py` 增加獨立路由、雙尺寸、重整、原生音訊和進世界後首筆紀錄的檢查。PWA 基準使用合成待孵化狀態量測儀式，再回到原日常路徑量測。

## 心血盤點

下表保留前次還原的盤點。以 `git diff origin/main...HEAD`、`git log origin/main..HEAD`、`git show origin/main:<檔案>` 及各 commit 的 diff 查對原始程式與 PR #30（盤點時 HEAD 為 `81f4e9f`）。現行孵化以本頁的[獨立誕生主畫面](#獨立誕生主畫面)為準。

| 項目 | main 原有體驗 | PR #30 變更 | 本批處理 |
|---|---|---|---|
| 目標蛋與 Lumi 誕生 | `goals.js:submit` 首個目標成功後走 `#birth`。`birth.js:view/mount` 三次輕觸，依序細裂、擴大、開殼，最後「你好，我是 Lumi。從現在起，我們一起慢慢走。」核對 main 的 JS，孵化只呼叫 `first-hatch`，前兩次裂痕音呼叫由 `93e731d` 接入。 | `71941e6` 以減少首次點擊為目標，`3524f75` 改在首頁一步開殼（`stage=home?3:stage+1`），在開殼前即標 done。獨立路由的三階段仍在，首開引導改走首頁。 | 兩個入口共用三階段與本機進度，揭曉後才標 done。既已誕生的世界可照常進入。沿用 design-v1 造型、三段音效與首頁快速確認。 |
| 歡迎頁 | `app.js:welcomeView` 說「從一顆目標蛋，開始你的故事。記下真實的努力，收集成長的痕跡。建立第一個目標後，新的陪伴也將誕生。」 | `3524f75` 改為「一次專心完成一個目標」「每天做三件小事，Lumi 陪你長大。」 | 還原目標蛋主標與真實努力文案，沿用直接開始、帳號入口與訪客提示。 |
| 世界的問候與房間 | `app.js:worldView` 用姓名歡迎回來，「每一段投入，都值得被留下。」「照自己的步調，慢慢前進。」獨立的 `cabinet.png`、`plant.png` 佈置房間。 | `505e3c4` 改由 `TodayUI.view` 渲染，移除問候與舊房間圖層。 `93e731d` 接入家具完整的 3D 房間與姿勢。 | 首屏用緊湊問候保留原句；3D 房間加回兩件裝飾，保留今日三習慣與 Lumi 姿勢。 |
| 四主分頁與宇宙名稱 | `app.js:navigation` 提供世界／目標／紀錄／關係。`index.html` 頂欄叫「我的小小宇宙」。 | `3524f75` 改成今天／目標／紀錄，關係放到 `SHOW_PEOPLE_NAV` 後。宇宙名稱仍存在，`897327d` 在手機縮欄時隱藏；`871539b` 清掉共用英文小標。 | 四個分頁恢復並沿用 `dc8707f` 加大的手機觸控區；共用繁體名稱仍由頂欄提供，手機沿用緊湊版。 |
| 「認識你」 | `app.js:profileView` 在首次目標前以名字、簡介和時區認識玩家，承接 U-01 新流程。 | `3524f75` 把必填步移出主要首次路徑，保留 `#profile` 與帳號設定的個人資料入口。 | 保留新版零必填文字的首開，帳號選單的「編輯個人資料」開啟「認識你」頁，可填寫名字、簡介和時區，世界問候使用已設定的姓名。 |
| 交會、人物小劇場、待辦、未完成草稿 | `app.js:worldView` 顯示 `ConnectionsUI.worldMini` 與「待辦與下一步」，並提供草稿續寫與小劇場捷徑。 | `505e3c4` 以今日三習慣和快速確認作為首頁核心；資料和原有路由仍存在。 | 今日區塊後恢復待辦、草稿續寫與人物入口；交會由「關係」主分頁直接到達。 |
| 回訪、慶祝與無懲罰 | `worldView` 與 `index.html` 頁尾歡迎使用者照自己的步調回來；成果確認提示「這段努力已收藏」。 | `299db9c` 加入每日 streak、凍結和補記；`505e3c4` 接入姿勢與已確認才播放的慶祝。分支首頁已對較久未見保留「永遠歡迎你回來」；原設計稿的「好幾天沒見了…記一筆就好」有催促語氣。 | 留下回訪、三種姿勢、補記和成功慶祝。首頁沿用溫和語氣，凍結只描述連續紀錄，人工確認及既有累計照原契約。 |
| 首次指南與聲音控制 | main 有聲音設定及加到主畫面入口。 | `93e731d`、`81f4e9f` 整合 `/intro`、使用教學、指南和一鍵靜音。 | 沿用，指南同步世界與關係的分頁名稱。 |

首頁內嵌三下時，手機首開上限由 8 次增為 10 次。這次加入「走進我的世界」後為 11 次。歡迎頁、三步引導、誕生與世界共六個主畫面，快速確認仍在世界頁開啟。沿用 390×844 今日三習慣首屏、手機 48px 頂欄上限與零必填文字的驗收。

## 前端反應速度


下表以一次成功操作計算瀏覽器的主資料請求。上手事件獨立送出，無須等回應才能進下一步。

| 操作 | PR #30 原流程 | 本批流程 |
|---|---|---|
| 已有世界，重新開啟首頁 | 首次 `capabilities → auth/me → state`，渲染時再 `auth/me → state`，共 5 次串行。 | `capabilities` 和 `auth/me` 並行，首頁外框可先顯示，再讀一次 `state`，共 3 次、2 批。 |
| 一般切頁 | 進世界／目標／目標建立皆 `auth/me → state`，詳細目標另讀自身資料及儀表板。 | 世界和目標清單切入時用一次 `state` 回讀跨日及其他分頁更新。詳細目標保留自身及儀表板讀取；紀錄和已有快照的本機操作可直接呈現。 |
| 開始訪客 | 新訪客 1 次 `auth/guest`。已有世界 3 次（`auth/guest → auth/me → state`）。 | 新訪客仍 1 次且立即顯示處理中。已有世界採用登入回應後換頁，背景讀一次 `state`，共 2 次。 |
| 建立首個目標 | 首開精靈 `POST goals → auth/me → state`，兩個讀取回來才見蛋。舊精靈也是先 GET 回讀才進獨立孵化。 | `POST goals` 成功即顯示獨立主舞台。按「走進我的世界」才讀 `state`，共 2 次，且只有寫入在顯示蛋之前。 |
| 快速確認＋繼續 | `auth/me → POST drafts → POST confirm → state`，繼續時重讀 `auth/me → state`，共 6 次。 | 短期伺服器快照可用時，`POST drafts → POST confirm → state`，共 3 次。快照較舊或接近午夜時額外查 1 次權威時間。繼續使用剛驗證的快照；等待中在表單和習慣列標示，失敗恢復可重試狀態。 |
| 經歷保存後開啟核對 | 草稿寫入 → `auth/me → state → GET draft`，共 4 次，另有原有時間驗證及需要時的人物查詢。 | 由草稿寫入回應更新清單及核對頁，共 1 次，原有時間驗證及人物查詢依流程使用。 |
| 帳密登入有世界的帳號 | `POST auth/login` 後兩組 `auth/me → state`，共 5 次。 | 已驗證的登入回應即切世界或首次設定；有世界才背景讀 `state`，共 2 次。 |
| Google 成功交換後進既有世界 | 從交換開始，`exchange → auth/me → status → auth/me → state → auth/me → state`，共 7 次。 | 從交換開始，`exchange → status → state`，共 3 次。以交換回應帶回的 CSRF 查同一工作階段的收據，收據驗證成功即切畫面再讀世界。同 Owner 升級只需交換及查收據並保留表單。回應不明仍核對 Session 與收據。 |
| 登出 | 等 `POST auth/logout` 完成才回歡迎頁。 | 歡迎頁同步切換，`POST auth/logout` 在背景以 `keepalive` 撤銷當前工作階段。若撤銷失敗，歡迎頁會提示並提供重試；新的身分寫入等撤銷結果，避免舊登出回應刪除新工作階段的 Cookie。 |

能力設定成功載入後在該頁共用一份。資料保存服務尚未開放的入口仍保留原有手動重新連線流程。世界頁的情境教學挪到今日區塊之後，三個習慣與快捷操作可在首屏使用。首頁待辦恢復與 main 相同的原始 checkbox，測試改驗證顯示在習慣之後。

## 本機驗證

實際命令與結果見[驗收紀錄](../ACCEPTANCE.md)。Google 走本機 GIS／驗證器替身。誕生音效順序以 `WorldAudio.play` 替身檢查，另用 Chromium 原生播放器確認三段音效開始播放、世界 BGM 連續播放。

## 修改檔案

- `app/static/` 的 `app.js`、`app-shell.css`、`art.css`、`birth.js`、`birth.css`、`today.js`、`today.css`、`celebrate.js`、`experience.js`、`goals.js`、`index.html`、`product-guide.js`、`product-guide.css`。
- `browser_tests/` 的 `intro_support.py`，以及 `test_birth_interaction.py`、`test_draft_review.py`、`test_experience_four_steps.py`、`test_experience_people_picker.py`、`test_gate_a_evidence.py`、`test_google_world_transition.py`、`test_guest_save_copy.py`、`test_guest_start_guard.py`、`test_home_habits.py`、`test_integration_person_details.py`、`test_journey.py`、`test_logout_recovery.py`、`test_lw_pwa_shell.py`、`test_media_flow.py`、`test_onboarding.py`、`test_people.py`、`test_product_guide_integration.py`、`test_public_alpha_ui.py`、`test_public_password_browser.py`、`test_rc_browser_flow.py`、`test_release_a_delivery.py`、`test_theater_wireframe.py`、`test_today.py`。
- `tests/frontend_birth_lifecycle.cjs`、`tests/frontend_today.cjs`。
- 心血盤點、[原 MLP P0 規格的現行修訂連結](UX_REDESIGN_MLP_P0.md)、[演進紀錄](../EVOLUTION.md)及[驗收紀錄](../ACCEPTANCE.md)。
