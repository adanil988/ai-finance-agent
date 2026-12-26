# AI Finance Agent — Backend (`services/ai-backend`)

Python 3.13 + FastAPI + Pydantic v2 backend servisi. Paket yönetimi `uv` ile yapılır.

## Kurulum ve Çalıştırma

```powershell
# Bağımlılıkları kur
python -m uv sync

# Geliştirme sunucusunu başlat
python -m uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Sağlık kontrolü
# GET http://127.0.0.1:8000/api/v1/health
```

## Kalite ve Test Komutları

```powershell
python -m uv run ruff check .
python -m uv run ruff format --check .
python -m uv run mypy app tests
python -m uv run pytest -v
```
