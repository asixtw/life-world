"""以 Node 執行今天與慶祝層的純邏輯。"""
import os
from pathlib import Path
import shutil
import subprocess

import pytest


def test_today_frontend():
    node = os.environ.get('LIFEWORLD_NODE') or shutil.which('node')
    if not node:
        pytest.skip('需 Node 驗證今天頁與慶祝文案')
    result = subprocess.run([node, str(Path(__file__).with_name('frontend_today.cjs'))],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
