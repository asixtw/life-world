"""為自行啟動服務的瀏覽器案例保留本機隨機埠。"""
from contextlib import contextmanager
from pathlib import Path
import socket
from tempfile import gettempdir
import threading
import time

import uvicorn


def isolated_temp_directory(path):
    """解析符號連結後，只接受暫存子目錄並排除正式資料。"""
    directory = path.resolve()
    temporary_roots = {Path(gettempdir()).resolve(), Path('/tmp').resolve(), Path('/private/tmp').resolve()}
    real_data = Path(__file__).resolve().parents[1] / 'data'
    if not temporary_roots.intersection(directory.parents) or directory.is_relative_to(real_data.resolve()):
        raise ValueError('必須使用本機暫存子目錄')
    return directory


@contextmanager
def serve_app(app):
    """測試服務共用已綁定的 socket，避免尋找空埠與啟動之間的競爭。"""
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        url = f'http://127.0.0.1:{sock.getsockname()[1]}'
        server = uvicorn.Server(uvicorn.Config(app, log_level='error', proxy_headers=False))
        thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while thread.is_alive() and not server.started and time.monotonic() < deadline:
                time.sleep(.02)
            assert server.started, '隔離測試服務未能啟動'
            yield url
        finally:
            server.should_exit = True
            thread.join(5)
