"""領域操作；每次人工確認在所選 backend 的單一交易內提交。"""  # 說明此模組的責任與實作邊界
from datetime import date, datetime, timedelta, timezone  # 處理 UTC、發生時間與期限
from decimal import Decimal  # 以精確十進位處理貢獻量，避免浮點誤差
from io import BytesIO  # 將圖片內容包裝成記憶體檔案
from pathlib import PurePath  # 以跨平台方式組合檔案路徑
from uuid import uuid4  # 產生不依賴名稱的唯一識別碼
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError  # 使用 IANA 時區轉換日期與時間
import hashlib  # 計算工作階段、圖片或請求內容的雜湊
import json  # 序列化資料與還原資料庫中的清單
import secrets  # 產生隨機驗證代碼並進行固定時間比較
import warnings  # 將過大圖片的解壓縮警告改為拒絕

from PIL import Image, UnidentifiedImageError  # 解析並驗證實際圖片內容

from .auth_rate_limit import receipt_write
from .ai import ManualAssistant  # 使用保留原文的手動整理提供者
from .errors import DomainError, require  # 共用領域錯誤與條件檢查
from .schemas import format_decimal  # 載入領域輸入模型或十進位格式工具
from .security import PASSWORDS, DUMMY_HASH, digest, new_session, require_registered  # 共用密碼、工作階段與帳號權限檢查
from .persons import PersonsMixin, is_profile_note, profile_receipts
from .person_experiences import PersonExperiencesMixin
from . import relation_sources
from .person_details import PersonDetailsMixin
from .confirm_targets import ConfirmTargetsMixin
from .draft_review import DraftReviewMixin,source_hash
from .streak import calculate_streak, lumi_mood
from .people import PeopleMixin  # 載入人物來源與互動事件服務擴充
from .connections import ConnectionsMixin  # 載入逐經歷人物角色與故事探索服務
from .goals import GoalsMixin  # 載入單一挑戰、日期安排與人工回顧。
from .postgres import execute_batch, execute_before_commit


def uid():  # 產生不依賴名稱的固定唯一識別碼
    return str(uuid4())  # 回傳產生不依賴名稱的固定唯一識別碼的結果


def encoded(value):  # 以穩定鍵序序列化 JSON，供指紋與資料保存使用
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))  # 回傳以穩定鍵序序列化 JSON，供指紋與資料保存使用的結果


class LifeWorld(DraftReviewMixin, PersonDetailsMixin, PersonsMixin, PersonExperiencesMixin, ConfirmTargetsMixin, GoalsMixin, ConnectionsMixin, PeopleMixin):  # 各模組共用既有交易與帳本。
    def __init__(self, db, policy, clock=None, assistant=None, *, settings=None):  # 注入資料庫、設定、時鐘與整理提供者
        self.relation_source_store = relation_sources.default_store(getattr(db, 'backend', 'sqlite'))
        self.settings = settings
        self.db = db  # 保存「self.db」供後續驗證或回傳使用
        self.policy = policy  # 保存「self.policy」供後續驗證或回傳使用
        self.clock = clock or (lambda: datetime.now(timezone.utc))  # 保存「self.clock」供後續驗證或回傳使用
        self.assistant = assistant or ManualAssistant()  # 保存「self.assistant」供後續驗證或回傳使用

    def now(self):  # 取得可注入測試時鐘的 UTC 時間
        return self.clock().astimezone(timezone.utc)  # 回傳取得可注入測試時鐘的 UTC 時間的結果

    def session(self, token, csrf=None, write=False):  # 核對登入期限，寫入操作另檢查 CSRF
        require(bool(token), 401, 'session_required', '請先開始訪客旅程或登入。')  # 驗證限制：請先開始訪客旅程或登入。
        sql = ('SELECT u.*,s.expires_at AS session_expires_at,s.csrf_token AS session_csrf '
               'FROM sessions s JOIN users u ON u.id=s.owner_id WHERE s.token_hash=?')
        if self.db.backend == 'postgresql':
            row = self.db.read_one(sql, (digest(token),))
        else:
            with self.db.connect() as c:
                row = c.execute(sql, (digest(token),)).fetchone()
        self._check_session(row, csrf, write)
        user = dict(row)
        user.pop('session_expires_at')
        return user, user.pop('session_csrf')

    def _check_session(self, row, csrf, write):
        """確認期限及固定時間 CSRF 比對，供查詢和撤銷共用。"""
        require(row is not None and datetime.fromisoformat(row['session_expires_at']) > self.now(),
                401, 'session_expired', '登入狀態已失效，請重新登入。')
        if write:
            require(bool(csrf) and secrets.compare_digest(csrf, row['session_csrf']),
                    403, 'csrf_failed', '安全驗證已失效，請重新整理後再試。')

    def public_user(self, user, csrf=None):  # 回傳公開帳號與伺服器當地日期。
        result = {k: user[k] for k in ('status', 'username', 'name', 'bio', 'timezone')}  # 準備本次操作的回傳資料
        result.update(owner_id=user['id'], lumi_hatched=bool(user['hatched_at']))  # 合併本次明確設定的欄位
        settings = self.settings
        result['repeat_rule_editor'] = settings is not None and (
            settings.repeat_rule_editor == 'all' or
            (settings.repeat_rule_editor == 'test' and user['status'] == 'registered' and
             user['username'] in settings.test_login_usernames)
        )
        result['server_now'] = self.now().isoformat()  # 與經歷禁止未來時間使用同一權威時鐘，僅新增唯讀metadata。
        result['today'] = self.now().astimezone(ZoneInfo(user['timezone'])).date().isoformat()  # 建立草稿與截止日依伺服器判定。
        if csrf:  # 依目前條件選擇下一步處理分支
            result['csrf_token'] = csrf  # 保存「result['csrf_token']」供後續驗證或回傳使用
        return result  # 回傳只回傳介面需要的公開帳號欄位的結果

    def guest(self, token, admission=None, timezone='Asia/Taipei'):  # 取得既有訪客身分或建立新的訪客世界
        if token:  # 依目前條件選擇下一步處理分支
            try:  # 保護可能失敗的操作，交由下方例外分支處理
                user, csrf = self.session(token)  # 核對登入期限，寫入操作另檢查 CSRF
                return self.public_user(user, csrf), None, False  # 回傳取得既有訪客身分或建立新的訪客世界的結果
            except DomainError as exc:  # 處理此類預期例外並保留明確失敗結果
                if exc.status != 401:  # 依目前條件選擇下一步處理分支
                    raise  # 中止目前操作並向呼叫端傳遞錯誤
        # 時區只套用到新訪客，重送或已登入時保留原設定。
        try:
            ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError):
            timezone = 'Asia/Taipei'
        with self.db.connect(write=True) as c:  # 開啟可回滾的寫入交易，相關修改一起提交
            if admission is not None: admission(c)  # 配額及身分新增必須同交易提交。
            owner = uid()  # 準備目前資料所屬帳號識別碼
            sql = "INSERT INTO users (id,status,name,timezone,created_at) VALUES (?,'guest',?,?,?)"
            parameters = (owner, '你', timezone, self.now().isoformat())
            if self.db.backend == 'postgresql':
                user = c.execute(sql + ' RETURNING *', parameters).fetchone()
            else:
                c.execute(sql, parameters)
                user = self._owned_user(c, owner)
            token, csrf = new_session(c, owner, self.now(), self.policy)
            return self.public_user(user, csrf), token, True  # 回傳取得既有訪客身分或建立新的訪客世界的結果

    def profile(self, owner, data):  # 保存個人介紹與時區
        with self.db.connect(write=True, owner=owner) as c:  # 開啟可回滾的寫入交易，相關修改一起提交
            _, user = execute_batch(c, [
                ('UPDATE users SET name=?,bio=?,timezone=? WHERE id=?', (data.name, data.bio, data.timezone, owner)),
                ('SELECT * FROM users WHERE id=?', (owner,)),
            ])
            return self.public_user(user.fetchone())

    def claim(self, user, data):  # 將原訪客世界升級為本機帳號並輪換工作階段
        require(user['status'] == 'guest', 409, 'already_registered', '目前已是本機帳號。')  # 驗證限制：目前已是本機帳號。
        password_hash = PASSWORDS.hash(data.password)  # 以密碼雜湊保存認證資料，不儲存明文
        with self.db.connect(write=True, owner=user['id']) as c:  # 開啟可回滾的寫入交易，相關修改一起提交
            current = self._owned_user(c, user['id'])  # 準備交易內重新讀取的帳號狀態
            require(current['status'] == 'guest', 409, 'already_registered', '帳號狀態已變更，請重新整理。')  # 驗證限制：帳號狀態已變更，請重新整理。
            require(not c.execute('SELECT 1 FROM users WHERE username=?', (data.username,)).fetchone(),
                    409, 'username_taken', '此帳號名稱已使用；請改名，或登入既有帳號。')  # 驗證限制：此帳號名稱已使用；請改名，或登入既有帳號。
            c.execute("UPDATE users SET status='registered',username=?,password_hash=? WHERE id=?",
                      (data.username, password_hash, user['id']))  # 更新帳號與個人介紹；值以參數傳入
            c.execute('DELETE FROM sessions WHERE owner_id=?', (user['id'],))  # 刪除登入工作階段；值以參數傳入
            token, csrf = new_session(c, user['id'], self.now(), self.policy)  # 產生隨機工作階段及 CSRF 代碼，資料庫僅存工作階段雜湊
            return self.public_user(self._owned_user(c, user['id']), csrf), token  # 回傳將原訪客世界升級為本機帳號並輪換工作階段的結果

    def login(self, data, existing_token=None, limiter=None, request=None, registered_only=False, allowed_usernames=None):
        """來源先限流、帳號採軟桶；失敗計數提交後才回HTTP錯誤。"""
        outcome=None
        with self.db.connect(write=True) as c:
            outcome=limiter.login_admission(c,request) if limiter else None
            if outcome is None:
                user=c.execute('SELECT * FROM users WHERE username=?',(data.username.lower(),)).fetchone()
                # Alpha只接受已預建registered帳號；未知或無效類型仍走替代hash，維持統一失敗語意。
                eligible=user is not None and (not registered_only or user['status']=='registered') and (allowed_usernames is None or user['username'] in allowed_usernames)
                valid=PASSWORDS.verify(data.password,user['password_hash'] if eligible and user['password_hash'] else DUMMY_HASH)
                if not eligible or not valid:
                    outcome=(limiter.failure(c,data.username) if limiter else None) or DomainError(401,'invalid_credentials','帳號或密碼不正確。')
                else:
                    if existing_token:
                        old=c.execute('SELECT s.*,u.status FROM sessions s JOIN users u ON u.id=s.owner_id WHERE token_hash=?',(digest(existing_token),)).fetchone()
                        if old and datetime.fromisoformat(old['expires_at'])>self.now() and old['owner_id']!=user['id'] and old['status']=='guest' and not data.discard_guest:
                            outcome=DomainError(409,'guest_conflict','此裝置有訪客世界。登入不會合併資料；若離開訪客身分，可能無法再次取回。')
                    if outcome is None:
                        if existing_token:c.execute('DELETE FROM sessions WHERE token_hash=?',(digest(existing_token),))
                        token,csrf=new_session(c,user['id'],self.now(),self.policy)
                        if limiter and limiter.enabled:limiter.reset_account(c,data.username)
                        result=self.public_user(user,csrf),token
        if outcome is not None:raise outcome
        return result

    def logout(self, token, csrf):
        require(bool(token), 401, 'session_required', '請先開始訪客旅程或登入。')
        revoke = getattr(self.db, 'session_revocation', None)
        with (revoke() if revoke else self.db.connect(write=True)) as c:
            token_hash = digest(token)
            row = c.execute('SELECT expires_at AS session_expires_at,csrf_token AS session_csrf '
                            'FROM sessions WHERE token_hash=?', (token_hash,)).fetchone()
            self._check_session(row, csrf, True)
            c.execute('DELETE FROM sessions WHERE token_hash=?', (token_hash,))

    @staticmethod  # 此共用檢查不需要讀取物件狀態
    def _owned_user(c, owner):  # 要求帳號存在
        user = c.execute('SELECT * FROM users WHERE id=?', (owner,)).fetchone()  # 執行目前交易中的參數化查詢
        require(user is not None, 401, 'session_required', '使用者不存在。')  # 驗證限制：使用者不存在。
        return user  # 回傳要求帳號存在的結果

    @staticmethod
    def _require_onboarded(user):
        require(user is not None, 401, 'session_required', '使用者不存在。')
        require(bool(user['hatched_at']), 409, 'first_goal_required', '請先建立第一個目標。')  # 驗證限制：請先建立第一個目標。
        return user

    def _onboarded(self, c, owner):  # 要求已建立第一個目標
        return self._require_onboarded(self._owned_user(c, owner))

    @staticmethod  # 此共用檢查不需要讀取物件狀態
    def _owned(c, table, item_id, owner):  # 限制查詢資料表並核對資源所屬帳號
        assert table in {'goals', 'people', 'drafts', 'evidence', 'notes', 'tasks'}  # 限制動態資料表或欄位名稱為程式內白名單
        row = c.execute('SELECT * FROM ' + table + ' WHERE id=? AND owner_id=?', (item_id, owner)).fetchone()  # 依白名單資料表、識別碼與所屬帳號查詢資源
        require(row is not None, 404, 'not_found', '找不到可存取的資料。')  # 驗證限制：找不到可存取的資料。
        return row  # 回傳限制查詢資料表並核對資源所屬帳號的結果

    _RECEIPT = 'SELECT * FROM requests WHERE owner_id=? AND operation=? AND request_id=?'

    @classmethod
    def _cached(cls, c, owner, operation, request_id, payload):  # 比較請求指紋，重送時回傳先前結果
        row = c.execute(cls._RECEIPT, (owner, operation, request_id)).fetchone()
        return cls._check_receipt(row, payload)

    @staticmethod
    def _check_receipt(row, payload):
        fingerprint = hashlib.sha256(encoded(payload).encode()).hexdigest()  # 準備穩定內容指紋
        if row:  # 依目前條件選擇下一步處理分支
            require(row['fingerprint'] == fingerprint, 409, 'idempotency_conflict', '同一提交代碼不能用於不同內容。')  # 驗證限制：同一提交代碼不能用於不同內容。
            return json.loads(row['response']), fingerprint  # 回傳比較請求指紋，重送時回傳先前結果的結果
        return None, fingerprint  # 回傳比較請求指紋，重送時回傳先前結果的結果

    @staticmethod  # 此共用檢查不需要讀取物件狀態
    def _remember(c, owner, operation, request_id, fingerprint, response, at_commit=False):
        sql = 'INSERT INTO requests VALUES (?,?,?,?,?)'
        params = (owner, operation, request_id, fingerprint, encoded(response))
        if at_commit:
            execute_before_commit(c, sql, params)
        else:
            c.execute(sql, params)

    def goal(self, owner, goal_id):  # 讀取目標及其行動累計
        with self.db.connect() as c:  # 在同一讀取交易取得一致資料
            self._onboarded(c, owner)  # 要求先建立 Bio 與第一個目標蛋
            return self._goal(c, goal_id, owner)  # 回傳讀取目標及其行動累計的結果

    def _related(self, c, user, goal_id, person_id, contributions):  # 驗證目標、人物與行動貢獻的權限及相互關聯
        statements = []
        if goal_id:
            statements.append(('SELECT * FROM goals WHERE id=? AND owner_id=?', (goal_id, user['id'])))
        if contributions:
            slots = ','.join('?' for _ in contributions)
            statements.append(('SELECT id,goal_id FROM actions WHERE owner_id=? AND id IN (' + slots + ')',
                               (user['id'], *(item.action_id for item in contributions))))
        rows = execute_batch(c, statements)
        goal = rows[0].fetchone() if goal_id else None
        if goal_id:
            require(goal is not None, 404, 'not_found', '找不到可存取的資料。')
        if person_id:  # 依人物選擇或人物資料狀態套用限制
            require_registered(user)  # 驗證限制：條件不成立即拒絕操作，避免部分寫入
            self._require_recordable_person(c, user['id'], person_id)  # 結構化人物型別不能由自由標籤繞過。
        if contributions:
            valid = {row['id'] for row in rows[-1] if row['goal_id'] == goal_id}
            require(all(item.action_id in valid for item in contributions), 422,
                    'invalid_action', '貢獻行動必須屬於本次選擇的目標。')
        return goal

    def _valid_time(self, occurred_at):  # 拒絕尚未發生的真實經歷
        require(occurred_at.astimezone(timezone.utc) <= self.now(), 422, 'future_event', '真實經歷的發生時間不能在未來。')  # 驗證限制：真實經歷的發生時間不能在未來。

    def create_draft(self, owner, data):  # 保存尚未確認、不計分的原始經歷草稿
        self._valid_time(data.occurred_at)  # 拒絕尚未發生的真實經歷
        with receipt_write(self.db, owner) as (c, charge):  # 開啟可回滾的寫入交易，相關修改一起提交
            statements = [('SELECT * FROM users WHERE id=?', (owner,))]
            if data.request_id:
                statements.append((self._RECEIPT, (owner, 'create_draft', data.request_id)))
            users, *receipts = execute_batch(c, statements)
            user = self._require_onboarded(users.fetchone())
            if data.request_id:
                old, fingerprint = self._check_receipt(receipts[0].fetchone(),
                                                       data.model_dump(mode='json', exclude={'request_id'}))
                if old is not None:
                    return old
            charge()
            self._related(c, user, data.goal_id, data.person_id, data.contributions)  # 驗證目標、人物與行動貢獻的權限及相互關聯
            draft_id, now = uid(), self.now().isoformat()  # 保存「(draft_id, now)」供後續驗證或回傳使用
            insert = ("INSERT INTO drafts VALUES (?,?,?,?,?,?,?,'draft',1,?,?)",
                      (draft_id, owner, data.goal_id, data.person_id, data.raw_text,
                       data.occurred_at.astimezone(timezone.utc).isoformat(),
                       encoded([v.model_dump() for v in data.contributions]), now, now))
            # 新草稿尚無延伸列，只有確實送出整理時才需要寫入。
            if data.story is not None or data.review is not None:
                c.execute(*insert)
                self._store_draft_content(c, owner, draft_id, data.raw_text, data.story, data.review)
                result = self._draft(c, owner, draft_id)
            else:
                _, rows = execute_batch(c, [insert, (self._DRAFT_ROWS + ' AND d.id=?', (owner, draft_id))])
                result = self._draft_response(rows.fetchone())
            if data.request_id:
                self._remember(c, owner, 'create_draft', data.request_id, fingerprint, result, at_commit=True)
            return result  # 回傳保存尚未確認、不計分的原始經歷草稿的結果

    _DRAFT_ROWS = ('SELECT d.*,s.payload AS story_payload FROM drafts d '
                   'LEFT JOIN draft_stories s ON s.draft_id=d.id WHERE d.owner_id=?')

    def _draft(self, c, owner, draft_id):  # 讀取有權限的草稿並還原貢獻清單
        row = c.execute(self._DRAFT_ROWS + ' AND d.id=?', (owner, draft_id)).fetchone()
        require(row is not None, 404, 'not_found', '找不到可存取的資料。')
        return self._draft_response(row)

    @staticmethod
    def _draft_response(row):
        result = dict(row)
        result['contributions'] = json.loads(result['contributions'])  # 保存「result['contributions']」供後續驗證或回傳使用
        story = result.pop('story_payload')
        payload = json.loads(story) if story is not None else None
        # 新舊Revision混用時，未知版本不可誤當舊StoryInput再被覆寫；保留原列供相容讀取器處理。
        require(not isinstance(payload,dict) or '_format' not in payload or payload['_format']=='experience_draft_v2',
                409,'draft_format_unsupported','這份草稿使用較新的格式，請保留內容並使用相容版本開啟；尚未修改資料。')
        envelope=isinstance(payload,dict) and payload.get('_format')=='experience_draft_v2'
        result['story']=payload.get('story') if envelope else payload
        result['review']=payload.get('review') if envelope else None
        result['raw_sha256']=source_hash(result['raw_text'])  # 來源重核對只綁定本Owner原文，不是新的事實。
        return result  # 回傳讀取有權限的草稿並還原貢獻清單的結果

    def draft(self, owner, draft_id):  # 讀取原始草稿與人工貢獻設定
        with self.db.connect() as c:  # 在同一讀取交易取得一致資料
            self._onboarded(c, owner)  # 要求先建立 Bio 與第一個目標蛋
            return self._draft(c, owner, draft_id)  # 回傳讀取原始草稿與人工貢獻設定的結果

    def edit_draft(self, owner, draft_id, data):  # 檢查版本後更新尚未確認的草稿
        self._valid_time(data.occurred_at)  # 拒絕尚未發生的真實經歷
        with self.db.connect(write=True, owner=owner) as c:  # 開啟可回滾的寫入交易，相關修改一起提交
            user = self._onboarded(c, owner)  # 準備目前帳號及其身分資料
            draft = self._draft(c, owner, draft_id)  # 準備目前尚未確認的原始經歷
            require(draft['status'] == 'draft', 409, 'already_confirmed', '已確認的原始紀錄不可用草稿方式修改。')  # 驗證限制：已確認的原始紀錄不可用草稿方式修改。
            require(draft['revision'] == data.expected_revision, 409, 'revision_conflict', '草稿已有新版，請重新載入。')  # 驗證限制：草稿已有新版，請重新載入。
            self._related(c, user, data.goal_id, data.person_id, data.contributions)  # 驗證目標、人物與行動貢獻的權限及相互關聯
            from .schemas import StoryInput,DraftReview
            story=data.story if 'story' in data.model_fields_set else (StoryInput.model_validate(draft['story']) if draft['story'] is not None else None)
            review=data.review if 'review' in data.model_fields_set else (DraftReview.model_validate(draft['review']) if draft['review'] is not None else None)
            self._store_draft_content(c,owner,draft_id,data.raw_text,story,review)
            c.execute('UPDATE drafts SET raw_text=?,occurred_at=?,goal_id=?,person_id=?,contributions=?,revision=revision+1,updated_at=? WHERE id=? AND owner_id=?',
                      (data.raw_text, data.occurred_at.astimezone(timezone.utc).isoformat(), data.goal_id, data.person_id,
                       encoded([v.model_dump() for v in data.contributions]), self.now().isoformat(), draft_id, owner))  # 更新經歷草稿；值以參數傳入
            return self._draft(c, owner, draft_id)  # 回傳檢查版本後更新尚未確認的草稿的結果

    def suggest(self, owner, draft_id):  # 建立可手動審閱的整理候選，不寫入正式事實
        # 候選整理即使目前是ManualAssistant，也屬登入功能，避免未來provider接入後越權。
        with self.db.connect() as c:
            require_registered(self._owned_user(c, owner))
        draft = self.draft(owner, draft_id)  # 準備目前尚未確認的原始經歷
        require(draft['status'] == 'draft', 409, 'already_confirmed', '這份草稿已經確認。')  # 驗證限制：這份草稿已經確認。
        try:  # 保護可能失敗的操作，交由下方例外分支處理
            return self.assistant.suggest(draft['raw_text'])  # 回傳建立可手動審閱的整理候選，不寫入正式事實的結果
        except Exception:  # 處理此類預期例外並保留明確失敗結果
            raise DomainError(503, 'assistant_unavailable', '整理服務暫時不可用；原文已保存，可手動完成。')  # 中止目前操作並向呼叫端傳遞錯誤

    def _award(self, c, owner, experience_id, now):  # 新增唯一經歷積分帳目
        event_id = uid()  # 準備互動或積分事件的唯一識別碼
        execute_before_commit(c, 'INSERT INTO reward_ledger(id,owner_id,experience_id,points,rule_version,created_at) VALUES (?,?,?,?,?,?)',
                              (event_id, owner, experience_id, self.policy.points_per_experience, self.policy.rule_version, now))
        return event_id  # 回傳新增唯一經歷積分帳目的結果

    def confirm(self, owner, draft_id, data):  # 以單一交易保存經歷、貢獻、人物更新與一次積分
        with receipt_write(self.db, owner) as (c, charge):  # 開啟可回滾的寫入交易，相關修改一起提交
            users, drafts, receipts = execute_batch(c, [
                ('SELECT * FROM users WHERE id=?', (owner,)),
                (self._DRAFT_ROWS + ' AND d.id=?', (owner, draft_id)),
                (self._RECEIPT, (owner, 'confirm', data.request_id)),
            ])
            user = self._require_onboarded(users.fetchone())
            draft_row = drafts.fetchone()
            require(draft_row is not None, 404, 'not_found', '找不到可存取的資料。')
            draft = self._draft_response(draft_row)
            payload = data.model_dump(mode='json')  # 準備將送出或用於指紋比對的完整內容
            for key in ('interaction_type', 'interaction_event_id', 'person_updates', 'story', 'story_reviewed'):  # 省略新版預設以維持舊提交指紋
                if payload[key] is None or payload[key] is False or payload[key] == 'unknown' or payload[key] == []:  # 僅移除未指定的新欄位
                    payload.pop(key)  # 移除未指定的新欄位，避免相同舊請求被誤判為內容衝突
            payload['draft_id'] = draft_id  # 保存「payload['draft_id']」供後續驗證或回傳使用
            cached, fingerprint = self._check_receipt(receipts.fetchone(), payload)
            if cached:  # 若為相同提交重送，沿用已保存結果
                return cached  # 回傳先前成功結果，避免重送造成重複寫入
            charge()
            require(draft['status'] == 'draft', 409, 'already_confirmed', '這份草稿已確認，不能重複計入。')  # 驗證限制：這份草稿已確認，不能重複計入。
            require(draft['revision'] == data.expected_revision, 409, 'revision_conflict', '草稿已有新版，請重新核對。')  # 驗證限制：草稿已有新版，請重新核對。
            data=self._prepare_review_confirm(c,owner,draft,data)
            goal = self._related(c, user, draft['goal_id'], data.person_id, data.contributions)
            if data.story is not None:  # 新版明確區分參與與提及
                require(data.story_reviewed, 422, 'story_review_required', '請先核對這段故事的人物參與及提及。')  # 不將候選直接轉成正式角色
                self._validate_story(c, owner, draft['raw_text'], data.story)  # 先核對全部來源與所有權
                require(not data.person_id or data.person_id in [p.person_id for p in data.story.participants], 422, 'primary_not_participant', '主要關聯人物必須是本次參與者；提及者請在提及區配對。')  # 避免舊主要人物欄位誤用身分
            require(not (data.story and data.story.pending_person and (data.pending_people or data.targeted_person_updates or data.birthday_updates or data.employment_updates)),
                    422,'ambiguous_person_updates','單人與多人待建立契約不可混用。')
            if data.story is not None and data.story.pending_person:
                # 指紋已先保存原請求；新增人物與後續經歷、獎勵共享同一交易，任何錯誤全部回滾。
                from .schemas import PersonCreate, StoryParticipant, StoryMention
                pending = data.story.pending_person
                person = self._create_person(c, owner, PersonCreate(name=pending.name))
                story = data.story.model_copy(deep=True)
                story.pending_person = None
                if pending.relation == 'mention':
                    story.mentions.append(StoryMention(name=pending.name, start=pending.start, end=pending.start + len(pending.name), person_id=person['id']))
                else:
                    story.participants.append(StoryParticipant(person_id=person['id'], interacted=pending.relation == 'interaction'))
                data = data.model_copy(update={'story': story, 'person_id': data.person_id or (person['id'] if pending.relation != 'mention' else None)})
            data, targeted_updates, pending_refs = self._resolve_confirm_targets(c, owner, user, draft, data)
            experience_id, now = uid(), self.now().isoformat()  # 保存「(experience_id, now)」供後續驗證或回傳使用
            statements = [('INSERT INTO experiences(id,owner_id,draft_id,goal_id,person_id,raw_text,summary,occurred_at,created_at) VALUES (?,?,?,?,?,?,?,?,?)',
                      (experience_id, owner, draft_id, draft['goal_id'], data.person_id,
                       draft['raw_text'], data.summary, draft['occurred_at'], now))]
            statements.extend(self._goal_contribution_writes(user, goal, experience_id, draft['occurred_at'], data.contributions))
            statements.extend(('INSERT INTO tasks (id,owner_id,experience_id,title) VALUES (?,?,?,?)',
                               (uid(), owner, experience_id, title)) for title in data.tasks)
            statements.append(('INSERT INTO experience_stories(experience_id,owner_id) VALUES (?,?)',
                               (experience_id, owner)))  # 舊 API 先保留待核對狀態
            execute_batch(c, statements)
            if data.story is not None: self._write_story(c, owner, experience_id, draft['raw_text'], data.story)  # 正式保存逐經歷角色
            event_id = self._attach_story_event(c, owner, experience_id, data.story, data, draft['occurred_at']) if data.story is not None else self._attach_interaction(c, owner, experience_id, data.person_id, data, draft['occurred_at'])  # 新角色只計直接互動，舊行為相容
            for target_id, update in targeted_updates:
                self._apply_person_updates(c, owner, target_id, experience_id, [update])
            self._apply_person_updates(c, owner, data.person_id, experience_id, data.person_updates)  # 僅套用明確勾選的人物更新；任何失敗皆回滾
            self._apply_person_basic_candidates(c, owner, draft, data, pending_refs, experience_id)
            reward_id = self._award(c, owner, experience_id, now)  # 只為本次已確認經歷新增一次積分帳目
            execute_before_commit(c, "UPDATE drafts SET status='confirmed',updated_at=? WHERE id=? AND owner_id=?",
                                  (now, draft_id, owner))
            result = {'experience_id': experience_id, 'reward_event_id': reward_id, 'points_awarded': self.policy.points_per_experience,
                      'rule_version': self.policy.rule_version, 'confirmed_at': now}  # 準備本次操作的回傳資料
            if pending_refs:
                result['created_people'] = pending_refs
            if event_id:  # 依目前條件選擇下一步處理分支
                result['interaction_event_id'] = event_id  # 保存「result['interaction_event_id']」供後續驗證或回傳使用
            self._remember(c, owner, 'confirm', data.request_id, fingerprint, result, True)
            return result  # 回傳以單一交易保存經歷、貢獻、人物更新與一次積分的結果

    def create_person(self, owner, data):  # 建立人物並保留舊角色欄位的相容性
        with self.db.connect(write=True, owner=owner) as c:  # 開啟可回滾的寫入交易，相關修改一起提交
            user = self._onboarded(c, owner)  # 準備目前帳號及其身分資料
            require_registered(user)  # 驗證限制：條件不成立即拒絕操作，避免部分寫入
            return self._create_person(c, owner, data)

    def _create_person(self, c, owner, data):
        """在呼叫者的交易內建立人物，不開第二個連線。"""
        person_id = uid()  # 準備新人物的唯一識別碼
        roles = data.roles or ([data.role] if data.role else [])  # 準備多角色清單；未提供新欄位時沿用舊角色完整文字
        c.execute('''INSERT INTO people(id,owner_id,name,role,notes,created_at,roles,tags,category,followed,common_context)
                     VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                  (person_id, owner, data.name, data.role or '、'.join(roles), data.notes, self.now().isoformat(),
                   encoded(roles), encoded(data.tags), data.category, data.followed, data.common_context))  # 原生 bool 同時適用 SQLite 與 PG。
        return self._person(c, owner, person_id)  # 回傳建立人物並保留舊角色欄位的相容性的結果

    def upload(self, owner, goal_id, filename, mime, content):  # 驗證權限與圖片內容後保存目標佐證
        # Authorize before parsing the content, and recheck within the write transaction.
        self.goal(owner, goal_id)  # 讀取目標及其行動累計
        require(bool(filename) and '\\' not in filename and PurePath(filename).name == filename and len(filename) <= 200,
                422, 'invalid_filename', '請使用不含路徑的圖片檔名。')  # 驗證限制：請使用不含路徑的圖片檔名。
        require(bool(content), 422, 'empty_upload', '圖片不可為空。')  # 驗證限制：圖片不可為空。
        require(len(content) <= self.policy.max_upload_bytes, 413, 'upload_too_large', '圖片超過開發設定的上限。')  # 驗證限制：圖片超過開發設定的上限。
        accepted = {'image/png': 'PNG', 'image/jpeg': 'JPEG'}  # 準備上傳 MIME 類型與實際圖片格式的對照
        require(mime in accepted, 415, 'unsupported_media', '目前支援 PNG 與 JPEG 圖片。')  # 驗證限制：目前支援 PNG 與 JPEG 圖片。
        try:  # 保護可能失敗的操作，交由下方例外分支處理
            with warnings.catch_warnings():  # 以區塊生命週期確保資源在結束時關閉
                warnings.simplefilter('error', Image.DecompressionBombWarning)  # 執行此模組的共用工具操作
                with Image.open(BytesIO(content)) as image:  # 以區塊生命週期確保資源在結束時關閉
                    if image.format != accepted[mime] or image.width * image.height > 16000000:  # 依目前條件選擇下一步處理分支
                        raise ValueError('Image format or dimensions rejected')  # 中止目前操作並向呼叫端傳遞錯誤
                    image.verify()  # 檢查實際圖片結構，拒絕只有副檔名或 MIME 看似正確的損毀檔案
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):  # 處理此類預期例外並保留明確失敗結果
            raise DomainError(415, 'invalid_image', '圖片格式不符或檔案已損毀。')  # 中止目前操作並向呼叫端傳遞錯誤
        checksum = hashlib.sha256(content).hexdigest()  # 準備上傳內容的 SHA-256 指紋
        with self.db.connect(write=True, owner=owner) as c:  # 開啟可回滾的寫入交易，相關修改一起提交
            goal = self._owned(c, 'goals', goal_id, owner)  # 準備目前選定的目標資料
            require(goal['status'] == 'active' and not goal['ended_at'], 409, 'goal_completed', '收藏後不再新增佐證。')  # 待回顧仍可提交完成佐證。
            old = c.execute('SELECT id,filename,mime,size,created_at FROM evidence WHERE owner_id=? AND goal_id=? AND digest=?',
                            (owner, goal_id, checksum)).fetchone()  # 查詢圖片佐證；值以參數傳入
            if old:  # 依目前條件選擇下一步處理分支
                return dict(old)  # 回傳驗證權限與圖片內容後保存目標佐證的結果
            evidence_id, now = uid(), self.now().isoformat()  # 保存「(evidence_id, now)」供後續驗證或回傳使用
            c.execute('INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?,?)',
                      (evidence_id, owner, goal_id, filename, mime, checksum, content, len(content), now))  # 新增圖片佐證；值以參數傳入
            return {'id': evidence_id, 'filename': filename, 'mime': mime, 'size': len(content), 'created_at': now}  # 回傳驗證權限與圖片內容後保存目標佐證的結果

    def evidence(self, owner, evidence_id):  # 讀取所屬帳號可存取的佐證內容
        with self.db.connect() as c:  # 在同一讀取交易取得一致資料
            self._onboarded(c, owner)  # 要求先建立 Bio 與第一個目標蛋
            return dict(self._owned(c, 'evidence', evidence_id, owner))  # 回傳讀取所屬帳號可存取的佐證內容的結果

    def complete(self, owner, goal_id, data):  # 檢查佐證與人工確認後收藏目標成果
        with receipt_write(self.db, owner) as (c, charge):  # 開啟可回滾的寫入交易，相關修改一起提交
            self._onboarded(c, owner)  # 要求先建立 Bio 與第一個目標蛋
            goal = self._owned(c, 'goals', goal_id, owner)  # 準備目前選定的目標資料
            payload = dict(data.model_dump(mode='json'), goal_id=goal_id)  # 準備將送出或用於指紋比對的完整內容
            if payload.get('expected_revision') is None: payload.pop('expected_revision', None)  # 保留舊完成請求的去重指紋。
            cached, fingerprint = self._cached(c, owner, 'goal:complete', data.request_id, payload)  # 比較請求指紋，重送時回傳先前結果
            if cached:  # 若為相同提交重送，沿用已保存結果
                return cached  # 回傳先前成功結果，避免重送造成重複寫入
            charge()
            require(goal['status'] == 'active' and not goal['ended_at'], 409, 'already_completed', '這次挑戰已完成或結束。')  # 不恢復歷史目標。
            require(data.expected_revision is not None or goal['deadline'] is None, 422, 'revision_required', '請重新檢視目標並帶入版本後確認成果。')  # 新式目標不可略過版本；舊完成請求仍相容。
            require(data.expected_revision is None or goal['revision'] == data.expected_revision, 409, 'revision_conflict', '目標已有更新，請重新核對成果。')  # 新介面帶入版本，舊重送仍相容。
            for evidence_id in data.evidence_ids:  # 逐項處理清單中的資料，保留目前交易或查詢條件
                evidence = self._owned(c, 'evidence', evidence_id, owner)  # 限制查詢資料表並核對資源所屬帳號
                require(evidence['goal_id'] == goal_id, 404, 'not_found', '找不到此目標的佐證。')  # 驗證限制：找不到此目標的佐證。
            completion_id, now = uid(), self.now().isoformat()  # 保存「(completion_id, now)」供後續驗證或回傳使用
            c.execute('INSERT INTO completions VALUES (?,?,?,?,?,?)',
                      (completion_id, owner, goal_id, encoded(data.evidence_ids), data.reflection, now))  # 新增目標完成紀錄；值以參數傳入
            c.execute("UPDATE goals SET status='completed',completed_at=?,reflection=?,revision=revision+1 WHERE id=? AND owner_id=?", (now, data.reflection, goal_id, owner))  # 成果與版本同時更新。
            c.execute("UPDATE pending_contributions SET status='unapplied' WHERE goal_id=? AND owner_id=? AND status='pending'", (goal_id, owner))  # 保留未採計歷史。
            result = {'completion_id': completion_id, 'goal_id': goal_id, 'status': 'completed', 'evidence_ids': data.evidence_ids, 'confirmed_at': now}  # 準備本次操作的回傳資料
            self._remember(c, owner, 'goal:complete', data.request_id, fingerprint, result)  # 把成功回應與去重提交代碼一起記入交易
            return result  # 回傳檢查佐證與人工確認後收藏目標成果的結果

    def create_note(self, owner, data):  # 保存私人準備、模擬或訊息草稿，不改正式成果
        with self.db.connect(write=True, owner=owner) as c:  # 開啟可回滾的寫入交易，相關修改一起提交
            user = self._onboarded(c, owner)  # 準備目前帳號及其身分資料
            if data.person_id:  # 依人物選擇或人物資料狀態套用限制
                require_registered(user)  # 驗證限制：條件不成立即拒絕操作，避免部分寫入
                self._owned(c, 'people', data.person_id, owner)  # 限制查詢資料表並核對資源所屬帳號
            for source_id in data.source_experience_ids:  # 逐項處理清單中的資料，保留目前交易或查詢條件
                self._source_experience(c, owner, source_id, [data.person_id] if data.person_id else None)  # 驗證引用來源確屬此帳號及相關人物
            note_id, now = uid(), self.now().isoformat()  # 保存「(note_id, now)」供後續驗證或回傳使用
            c.execute('INSERT INTO notes VALUES (?,?,?,?,?,?,?)', (note_id, owner, data.person_id, data.kind, data.title, data.content, now))  # 新增私人筆記；值以參數傳入
            for source_id in set(data.source_experience_ids):  # 逐項處理清單中的資料，保留目前交易或查詢條件
                c.execute('INSERT INTO note_sources(note_id,experience_id) VALUES (?,?)', (note_id, source_id))  # 新增私人筆記引用來源；值以參數傳入
            return dict(self._owned(c, 'notes', note_id, owner), source_experience_ids=data.source_experience_ids)  # 回傳保存私人準備、模擬或訊息草稿，不改正式成果的結果

    def _editable_note(self, c, owner, note_id):
        self._onboarded(c, owner)
        note = self._owned(c, 'notes', note_id, owner)
        # 共表的人物設定由正式回執辨識，對外使用與不存在資料相同的 404。
        require(not is_profile_note(note, profile_receipts(c, owner)),
                404, 'not_found', '找不到可存取的資料。')
        return note

    def edit_note(self, owner, note_id, data):
        with self.db.connect(write=True, owner=owner) as c:
            note = self._editable_note(c, owner, note_id)
            title = data.title if 'title' in data.model_fields_set else note['title']
            c.execute('UPDATE notes SET content=?, title=? WHERE id=? AND owner_id=?',
                      (data.content, title, note_id, owner))
            return self._note_with_sources(c, dict(note, content=data.content, title=title))

    def delete_note(self, owner, note_id):
        with self.db.connect(write=True, owner=owner) as c:
            self._editable_note(c, owner, note_id)
            # 來源只移除關聯，與筆記一起提交，保留原始經歷。
            c.execute('DELETE FROM note_sources WHERE note_id=?', (note_id,))
            c.execute('DELETE FROM notes WHERE id=? AND owner_id=?', (note_id, owner))

    def edit_task(self, owner, task_id, data):  # 更新待辦，不重複增加積分或行動進度
        with self.db.connect(write=True, owner=owner) as c:  # 開啟可回滾的寫入交易，相關修改一起提交
            self._onboarded(c, owner)  # 要求先建立 Bio 與第一個目標蛋
            self._owned(c, 'tasks', task_id, owner)  # 限制查詢資料表並核對資源所屬帳號
            c.execute('UPDATE tasks SET done=? WHERE id=? AND owner_id=?', (data.done, task_id, owner))  # 不以整數寫入 PG boolean。
            return dict(self._owned(c, 'tasks', task_id, owner))  # 回傳更新待辦，不重複增加積分或行動進度的結果

    def state(self, owner):  # 組合目前帳號的世界資料與開發設定
        with self.db.connect() as c:  # 在同一讀取交易取得一致資料
            users, people_rows, links, reward_rows, experience_rows, contributions, drafts, tasks = execute_batch(c, [
                ('SELECT * FROM users WHERE id=?', (owner,)),
                (self._STATE_PEOPLE, (owner, owner)),
                (self._STATE_PERSON_GOALS, (owner, owner)),
                ('SELECT * FROM reward_ledger WHERE owner_id=? ORDER BY created_at,id', (owner,)),
                ('SELECT * FROM experiences WHERE owner_id=? ORDER BY occurred_at DESC,id', (owner,)),
                ('SELECT experience_id, action_id, quantity FROM contributions WHERE owner_id=? ORDER BY action_id,id', (owner,)),
                (self._DRAFT_ROWS + " AND d.status='draft' ORDER BY d.updated_at DESC,d.id", (owner,)),
                ('SELECT * FROM tasks WHERE owner_id=? ORDER BY id', (owner,)),
            ])
            user = self._require_onboarded(users.fetchone())
            goals = self._load_goals(c, owner, user=user)
            people = self._state_people(people_rows, links, goals)
            rewards = [dict(row) for row in reward_rows]
            public_user = self.public_user(user)
            today = date.fromisoformat(public_user['today'])
            # 正式經歷只在確認交易中寫入，created_at 即確認時間。
            experiences = [dict(row) for row in experience_rows]
            streak = calculate_streak(user['timezone'], today, experiences)
            zone = ZoneInfo(user['timezone'])
            experience_by_id = {item['id']: item for item in experiences}
            today_ids = set()
            for item in experiences:
                item['contributions'] = []
                if datetime.fromisoformat(item['occurred_at']).astimezone(zone).date() == today:
                    today_ids.add(item['id'])
            # 讀回正式採計的數量，避免用送出內容或進度差值推算本次結果。
            today_done_action_ids = set()
            for row in contributions:
                experience_id, action_id = row['experience_id'], row['action_id']
                if experience_id not in experience_by_id:
                    continue
                experience_by_id[experience_id]['contributions'].append({
                    'action_id': action_id, 'quantity': format_decimal(Decimal(row['quantity'])),
                })
                if experience_id in today_ids:
                    today_done_action_ids.add(action_id)
            lumi = {'hatched': True, 'hatched_at': user['hatched_at'], 'care_state': 'neutral',
                    **lumi_mood(today, streak['last_record_date'])}
            return {'user': public_user, 'lumi': lumi, 'streak': streak,
                    'goals': goals, 'people': people, 'today_done_action_ids': sorted(today_done_action_ids),
                    'drafts': [self._draft_response(row) for row in drafts],
                    'experiences': experiences,
                    'tasks': [dict(row) for row in tasks],
                    'notes': self._notes(c, owner),
                    'rewards': {'total': sum(r['points'] for r in rewards), 'events': rewards},
                    'policy': {'mode': 'local-development', 'rule_version': self.policy.rule_version,
                               'points_per_experience': self.policy.points_per_experience, 'max_upload_bytes': self.policy.max_upload_bytes,
                               'allowed_mime_types': ['image/png', 'image/jpeg'], 'negative_decay': False, 'ai_provider': 'local-manual'}}  # 查詢經歷草稿；值以參數傳入
