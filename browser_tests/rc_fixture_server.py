"""僅隔離Chromium RC測試：固定日期與明示AI替身，禁止對外網路模型呼叫。"""
import argparse
from datetime import datetime,timezone
from pathlib import Path
import uvicorn
from app.main import create_app
from app.runtime import RuntimeSettings
from .local_server import isolated_temp_directory
from .synthetic_ai_provider import install_synthetic_ai


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data-dir',required=True,type=Path);parser.add_argument('--port',default=8003,type=int);args=parser.parse_args()
    # 此啟動器只能使用本機暫存資料，不沿用App日常資料或Cloud SQL。
    try:
        directory = isolated_temp_directory(args.data_dir)
    except ValueError as error:
        parser.error(str(error))
    app=create_app(data_dir=directory,settings=RuntimeSettings(backend='sqlite'),clock=lambda:datetime(2026,10,27,7,tzinfo=timezone.utc))
    install_synthetic_ai(app)
    uvicorn.run(app,host='127.0.0.1',port=args.port,access_log=False)


if __name__=='__main__':main()
