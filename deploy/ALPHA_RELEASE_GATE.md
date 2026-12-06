# Public Alpha 候選發布關卡（尚未授權部署）

工程配置與Alpha專用SQL以[候選配置](README.alpha-candidate.md)為準；GCP操作依Owner持有的Master Handoff 20261105 v1，舊交接包只作歷史參考。

本輪僅本機工程交付。維持 lw-api-main 私人與 hostfix 原狀；不得把 React gallery 當業務站。

## 待 Owner 逐項批准的變更

| 項目 | 候選變更 | 回復／停止 |
|---|---|---|
| 資料隔離 | 既有 Instance 另建 life_world_alpha、獨立 lw_alpha_app／權限角色；不得指向 life_world_dev | 停止 Alpha 寫入，保留隔離資料；刪除須另批准 |
| 執行服務 | 新 lw-api-alpha、獨立 runtime SA；使用經驗證 commit digest | 回復已驗證 revision；不得切換 main 流量 |
| Secret | 獨立 DB／HMAC Secret 參照，runtime 僅所需 accessor | 停止寫入／撤除該服務存取；不輸出秘密值 |
| 網路 | 確認 HTTPS URL、精確 Host/Origin、Secure Cookie、可信代理鏈 | 撤除 Alpha 公開入口；依現場 IAM/IAP 機制操作 |
| 容量 | min=0、max=1 候選；世界30總量／20每日、每人每日500次寫入／全站每日20000、64KiB請求、AI關閉 | LIFEWORLD_ALPHA_WRITES_ENABLED=false 停寫；雲端成本仍須監控 |

以上為候選參數，沒有執行任何雲端變更。max instances／配額不等於硬性帳單上限。公開前需現場驗證來源、IAM、跨帳號、實際 HTTPS Cookie/CSRF、PG 最小權限與備份回復。單純本機通過不可代替。

Alpha 提供匿名文字核心；預建 registered 帳號登入須另啟用 LIFEWORLD_ALPHA_LOGIN_ENABLED（預設 false）。claim、媒體辨識及佐證上傳維持封鎖；只有預建帳號可跨裝置回讀，匿名訪客沒有恢復保障。11/13 持久化受邀帳號與真實多模態另驗收。保留積分與 reward_ledger，沒有兌換或消費。


## 每日寫入額度驗收

`LIFEWORLD_ALPHA_OWNER_WRITES`（預設 500）和 `LIFEWORLD_ALPHA_GLOBAL_WRITES`（預設 20000）沿用原名，改按 Asia/Taipei 日曆日計算，以便和 App 日期及客服的「今天／明天」說法一致。以 Alpha 訪客世界 500 上限、每日新增 100 估算約 200 位活躍使用者。個人 500 次提供反覆測試空間，全站 20000 次約為 200 人各 100 次或 40 人各 500 次，可控制理論 250000 次的資料庫寫入負載。

在隔離環境驗證台北隔日 00:00 可重新寫入、前一天 23:59 仍維持滿額，以及今天白天的舊終身桶、昨日標記、時鐘倒退後的未來標記在首次成功寫入時原地歸 1。每日桶用既有的 `window_started_at` 儲存台北 00:00（UTC），標記等於今日才累計，無 schema 變更。驗證相符收據重送不消耗兩個每日桶，失敗交易不留下扣次。先全站後個人，兩種滿額分別回 HTTP 409 `alpha_global_daily_limit`、`alpha_owner_daily_limit`，文案須分辨「今天全站」與「你今天」，並說明明天重新計算及已保存內容仍可查看。日誌僅含滿額桶別。來源閘維持 3600 秒滾動。shared 模式的粗閘以全站單一共享來源計算，取 `min(alpha_shared_source_writes, alpha_global_writes)`。預設尖峰小時用全站每日 20000 次的約 15%，即 3000 次／小時，等同 revision 00073 實際生效的 `max(200, 3000)`。每人每日 500 次負責個人額度。Shared 來源閘不需新增部署環境變數，其他模式沿用每來源每小時預設 200 次。完整配置及文案見[候選配置](README.alpha-candidate.md#業務寫入每日額度)。
