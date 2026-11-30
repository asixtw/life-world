# Life World｜協作入口

> **2026-10-29 封測定稿 v1.0：**先讀[完整流程與驗收基準](BETA_FLOW_SPEC.md)。封測不做養分／積分／兌換獎勵；保留完成紀念與未達成旅程摘要，人物及來源不刪。劇場同時提供私人演練與示範情境；真實語音與圖片辨識均為封測門檻。下列長期製作項不全是封測必須整合項。

分工依 Boyi 於 2026-11-29（Asia/Taipei）的指示更新。團隊目前只有 Boyi，由 Boyi 負責產品決策與核准，Life World PM 負責規劃、Codex 實作、測試與交付。Jerry 與歐桑的原分工已於 2026-11-29 停用。

## 先從這裡開始

本輪交接：[劇場可靠性規格](theater/SESSION_RELIABILITY_SPEC.md)、[原型整合](theater/PROTOTYPE_INTEGRATION_2026-11-02.md)、[表單提示檢查](theater/VALIDATION_FEEDBACK_2026-11-02.md)、[Jerry Table Schema](../database/schema-2026-11-02/README.md)。草案與已實作分開，PG 未套用。

| 角色 | 先讀 | 職責 |
|---|---|---|
| **Boyi** | [流程／狀態](FLOWS_AND_STATES.md) | 產品決策與核准 |
| **Life World PM** | [現況基準](BASELINE.md)、[任務看板](TASK_BOARD.md)、[交付模板](HANDOFF_TEMPLATE.md) | 規劃、Codex 實作、測試與交付 |

原[角色分工](RESPONSIBILITIES.md)及[具名任務總入口](PROMPT_OUSANG_START.md)保留供追溯。任務看板與交接文件中的舊指派依本頁現行分工解讀。

目前本機 App 是 **v0.4.0／Python FastAPI＋SQLite＋原生前端**；[單一目標／三個習慣／回顧](../GOAL_FLOW_ACCEPTANCE.md)已實作，這批尚未推送 GitHub，Life World PM 仍須核對指定 commit。**React＋TypeScript、PostgreSQL、GCP** 是可後續調整的目標基準，尚未遷移；AI 供應商未定。舊交接包及原型仍保留原貌。

2026-10-29 本輪規格已由 Boyi 確認並落於本機；原十三類加音效第十四類，房間／姿勢明列 P1。新版尚未公告／發布／由同仁確認同步，不能沿用 2026-10-28 的通知或推送授權。完整規格、候選交付及工程驗收分別記錄。

## 交接與工作方式

資料庫工作由 Boyi 核准、Life World PM 執行。規劃前先讀[完整 Table Schema](../DATABASE_SCHEMA.md)，配合[DB／PG 接續規劃](../database/POSTGRESQL_HANDOFF.md)與 [001–005 結構快照](../database/schema_snapshot.json)。本機實際 schema 已唯讀核對；PostgreSQL、新媒體／辨識／夜間表仍是審查提案。本輪文件尚未發布 GitHub，先核對交接來源版本。

1. 先核對[版本與指紋](BASELINE.md)，從 Life World PM 核對的共同 Git commit 開工；本機舊快照僅作先前版本保存。
2. 讀[共同規格入口](../SPEC_INDEX.md)、[存放規則](../STORAGE_RULES.md)、[協作規則](../../CONTRIBUTING.md)、[共同產品指引](../PRODUCT_GUIDE.md)及[App 工作規則](../../AGENTS.md)。本目錄補充分工，不把目標寫成現有能力。
3. Life World PM 依 Boyi 核准的範圍選擇工作包，記錄執行者、可投入時間、分支與來源快照。
4. 獨立分支與明確修改範圍；元件先在展示目錄完成，不改正式交易。共用 API／資料表更動先列契約差異，由 Life World PM 核對技術影響，再交 Boyi 核准。
5. 以交付模板提交檔案、指令、結果、截圖與限制；Life World PM 核對體驗、整合與資料，交 Boyi 核准。
6. 工程功能完成後才移入[演進紀錄](../EVOLUTION.md)。文件、模擬、真實串接及已驗收分開標示。
7. 成員、任務或產品方向改變時，依[變更同步規則](CHANGE_CONTROL.md)更新相關規格與交接。本批規則依 Boyi 於 2026-10-28 最新指示先發布共用草案，正式定案與公告仍待完成；GitHub、成員本機與部署的更新狀態分開記錄。

## P0／P1／P2 製作與接續

- Life World PM 依流程、狀態及驗收條件規劃並執行修訂，核對 LW-TECH-001 契約與環境後交 Boyi 核准。
- 製作工作依[完整規格 v1.1](ART_DELIVERY_SPEC.md)先盤點沿用／修改／新增，再交 P0 操作核心、P1 圖示／六姿勢／房間／分層孵化／人物美術／動效、P2 五種音效各兩候選；各批自測、修正、審查，最終與 LW-SIM-001 同一專案整包交齊。資料庫只讀 LW-DB-001 仍另排。
- 審查後整合一條「登入 → 目標與排程 → 紀錄 → 草稿 → 確認 → 回饋 → 再登入回讀」；再擴充其他頁面。
- 不承諾人日／固定交付日期；第一包回報環境、可投入時間與實際阻礙後再排批次。11/13 是 POC 目標，不代表這一包已承諾全部上線。

Pro／ChatGPT 用於分析與製作，Codex／IDE 用於檔案與測試；實際功能及額度以執行時使用的帳號為準。訂閱存取與 API 使用分開，不替 App 選定 AI 供應商，見 [OpenAI 官方說明](https://learn.chatgpt.com/docs/auth)。

此協作包最初僅在本機建立；使用者已另行授權將現有 App 與共同規格發布 GitHub，範圍與實際檢查見[發布紀錄](../GITHUB_PUBLISH.md)。React／PostgreSQL 正式遷移及雲端部署仍未完成，候選元件依本輪規格及證據逐項審查；沒有代傳訊息或邀請夥伴。

十五位人物／三封面屬測試、POC 與封測 demo；正式版待評估。「人物劇場 → 情境體驗（示範角色）」已確認為封測入口；正式 App 接入仍待工程驗收。
