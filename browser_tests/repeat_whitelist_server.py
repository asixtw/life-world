"""白名單建立流程和人工走查共用的隔離 SQLite app factory。"""
from datetime import datetime, timezone
import os
from uuid import uuid4

from app.main import create_app
from app.runtime import RuntimeSettings
from app.security import PASSWORDS

USERNAME = 'cand1206e_reviewer'


def factory():
    """預建有自介的未孵化帳號，讓登入進入六步精靈。"""
    password = os.environ.pop('LW_SYNTH_REVIEW_PASSWORD')
    settings = RuntimeSettings(
        backend='sqlite', test_login_usernames=(USERNAME,),
        repeat_rule_editor=os.environ['LIFEWORLD_REPEAT_RULE_EDITOR'],
        password_login_enabled=False, registration_enabled=False,
    )
    if settings.repeat_rule_editor != 'test':
        raise ValueError('白名單驗收服務僅接受 test 模式')
    app = create_app(
        data_dir=os.environ['LIFEWORLD_DATA_DIR'], settings=settings,
        clock=lambda: datetime(2026, 10, 27, 7, tzinfo=timezone.utc),
    )
    service = app.state.service
    with service.db.connect(write=True) as db:
        db.execute(
            "INSERT INTO users(id,status,username,password_hash,name,bio,created_at) "
            "VALUES (?,'registered',?,?,?,?,?)",
            (uuid4().hex, USERNAME, PASSWORDS.hash(password),
             '合成走查', '合成自介', service.now().isoformat()),
        )
    return app
