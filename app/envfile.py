"""載入未納入版本庫的本機環境檔；不覆寫既有變數，也不記錄值。"""
from pathlib import Path
import os


def repo_root():
    return Path(__file__).resolve().parent.parent


def parse_env_file(path):
    """解析簡單的 KEY=VALUE 環境檔，忽略註解與匯出前綴。"""
    values = {}
    text = Path(path).read_text(encoding='utf-8')
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or line.startswith('['):
            continue
        if line.startswith('export '):
            line = line[7:].strip()
        if '=' not in line:
            continue
        name, value = line.split('=', 1)
        name = name.strip()
        if not name or not name.isidentifier() or name in values:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        values[name] = value
    return values


def load_local_env(root=None):
    """依序載入 .env 與 .env.local；行程中已存在的變數優先（例如 Cloud Run 與測試）。"""
    base = Path(root) if root is not None else repo_root()
    loaded = []
    for name in ('.env', '.env.local'):
        path = base / name
        if not path.is_file():
            continue
        for key, value in parse_env_file(path).items():
            if key not in os.environ:
                os.environ[key] = value
        loaded.append(name)
    return loaded
