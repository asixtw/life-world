"""本機合成AI授權服務：明示替身、零外部網路呼叫，不是Alpha或真Gemini。"""
from .integration_server import app
from .synthetic_ai_provider import install_synthetic_ai


install_synthetic_ai(app)
