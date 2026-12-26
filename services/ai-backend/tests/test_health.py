"""Smoke tests for FastAPI health check, request ID, and error envelope."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_endpoint_returns_ok_with_request_id() -> None:
    app = create_app(
        Settings(
            app_env="test",
            google_api_key="",
            openai_api_key="",
            anthropic_api_key="",
        )
    )
    client = TestClient(app)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers.get("X-Request-ID")
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "ai-backend"
    assert body["environment"] == "test"
    assert "timestamp" in body


def test_not_found_returns_standardized_error_envelope() -> None:
    app = create_app(Settings(app_env="test"))
    client = TestClient(app)

    response = client.get("/api/v1/non-existent", headers={"X-Request-ID": "req-test-404"})

    assert response.status_code == 404
    assert response.headers.get("X-Request-ID") == "req-test-404"
    body = response.json()
    assert "error" in body
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["error"]["request_id"] == "req-test-404"
    assert isinstance(body["error"]["details"], list)
    assert "Traceback" not in response.text


def test_app_starts_without_llm_api_keys_and_defaults_to_local_provider() -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        google_api_key="",
        openai_api_key="",
        anthropic_api_key="",
    )
    assert settings.default_llm_provider == "local"
    assert settings.gemini_store_interactions is False
    assert settings.gemini_model_extraction == "gemini-3.5-flash-lite"
    assert settings.gemini_model_analysis == "gemini-4-hydrogen"
    app = create_app(settings)
    assert app.title == "AI Finance Agent API"
