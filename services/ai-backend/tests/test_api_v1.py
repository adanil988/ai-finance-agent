"""Integration tests for all FastAPI v1 routes, IDOR, rate limits, and privacy (FAZ 10-14)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.agents import (
    AnalysisAgentOutput,
    CriticLLMOutput,
    ExtractedItem,
    ExtractionOutput,
    LLMCategorizationEntry,
    LLMCategorizationOutput,
    RiskAgentOutput,
    SavingsAgentOutput,
)
from app.core.config import Settings
from app.core.container import ServiceContainer
from app.llm import LLMRequest, LLMResponse, ModelProfile, TokenUsage
from app.main import create_app
from app.security.auth import AuthenticatedUser, get_current_user


class _ApiMockProvider:
    provider_name = "mock"

    def __init__(self, *, missing_currency: bool = False) -> None:
        self._missing_currency = missing_currency

    def resolve_model(self, profile: ModelProfile) -> str:
        return f"mock-{profile}"

    async def generate_structured[T: BaseModel](
        self,
        request: LLMRequest,
        response_model: type[T],
    ) -> LLMResponse[T]:
        if request.profile == "extraction":
            if self._missing_currency:
                out: BaseModel = ExtractionOutput(
                    items=[
                        ExtractedItem(
                            kind="expense",
                            description="Uçak bileti",
                            amount_minor=350_000,
                            currency=None,
                            occurred_date=date(2026, 12, 11),
                            confidence=Decimal("0.90"),
                        )
                    ]
                )
            else:
                out = ExtractionOutput(
                    items=[
                        ExtractedItem(
                            kind="income",
                            description="Maaş",
                            amount_minor=5_200_000,
                            currency="TRY",
                            occurred_date=date(2026, 12, 1),
                            confidence=Decimal("0.98"),
                        ),
                        ExtractedItem(
                            kind="expense",
                            description="Kira",
                            amount_minor=1_500_000,
                            currency="TRY",
                            occurred_date=date(2026, 12, 1),
                            confidence=Decimal("0.97"),
                        ),
                    ]
                )
        elif request.profile == "categorization":
            out = LLMCategorizationOutput(
                assignments=[
                    LLMCategorizationEntry(
                        item_index=0,
                        category_slug="salary_income",
                        reason_tr="Gelir.",
                        confidence=Decimal("0.99"),
                    ),
                    LLMCategorizationEntry(
                        item_index=1,
                        category_slug="housing",
                        reason_tr="Kira.",
                        confidence=Decimal("0.98"),
                    ),
                ]
            )
        elif request.profile == "analysis":
            out = AnalysisAgentOutput(insights=[])
        elif request.profile == "risk":
            out = RiskAgentOutput(risks=[])
        elif request.profile == "savings":
            out = SavingsAgentOutput(recommendations=[])
        else:
            out = CriticLLMOutput(decision="approved", issues=[])
        return LLMResponse(
            data=response_model.model_validate(out.model_dump()),
            provider="mock",
            model_id="mock-v1",
            usage=TokenUsage(input_tokens=50, output_tokens=25, total_tokens=75),
            latency_ms=3,
            estimated_cost_usd=Decimal("0.0001"),
        )


def _build_test_client(
    *,
    provider: _ApiMockProvider | None = None,
) -> tuple[TestClient, dict[str, UUID]]:
    settings = Settings(app_env="test", api_internal_secret=f"unit-{uuid4().hex}")
    app = create_app(settings)
    app.state.container = ServiceContainer(settings, provider=provider or _ApiMockProvider())

    user_ctx = {"id": uuid4()}

    async def _fake_user() -> AuthenticatedUser:
        return AuthenticatedUser(
            user_id=user_ctx["id"],
            email="test@example.invalid",
            role="authenticated",
        )

    app.dependency_overrides[get_current_user] = _fake_user
    return TestClient(app), user_ctx


def test_unauthenticated_endpoints_require_jwt() -> None:
    app = create_app(Settings(app_env="test"))
    client = TestClient(app)
    for method, path in (
        ("GET", "/api/v1/analysis"),
        ("GET", "/api/v1/transactions"),
        ("GET", "/api/v1/reports"),
        ("GET", "/api/v1/privacy/export"),
    ):
        resp = client.request(method, path)
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "UNAUTHORIZED"


def test_analysis_idor_cancel_and_security_headers() -> None:
    client, ctx = _build_test_client()
    user_a = ctx["id"]
    user_b = uuid4()

    resp = client.post(
        "/api/v1/analysis",
        json={"text": "Maaş 52000 TL, kira 15000 TL", "idempotency_key": "k-1"},
    )
    assert resp.status_code == 202
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    job_id = resp.json()["job_id"]

    # Duplicate idempotency key returns same job
    dup = client.post(
        "/api/v1/analysis",
        json={"text": "Maaş 52000 TL, kira 15000 TL", "idempotency_key": "k-1"},
    )
    assert dup.json()["deduplicated"] is True
    assert dup.json()["job_id"] == job_id

    # Owner reads completed job
    detail = client.get(f"/api/v1/analysis/{job_id}")
    assert detail.status_code == 200
    assert detail.json()["status"] == "completed"
    assert detail.json()["metrics"]["net_cashflow_minor"] == 3_700_000

    # User B cannot read User A's job (IDOR blocked with 404)
    ctx["id"] = user_b
    assert client.get(f"/api/v1/analysis/{job_id}").status_code == 404
    assert client.post(f"/api/v1/analysis/{job_id}/cancel").status_code == 404

    # Restore User A and generate report -> download -> delete account -> old link 404
    ctx["id"] = user_a
    rep_res = client.post("/api/v1/reports", json={"job_id": job_id, "title_tr": "Aralık Raporu"})
    assert rep_res.status_code == 201
    report_id = rep_res.json()["report"]["id"]
    download_url = rep_res.json()["download_url"]

    dl_ok = client.get(download_url)
    assert dl_ok.status_code == 200
    assert dl_ok.headers["content-type"] == "application/pdf"
    assert dl_ok.content.startswith(b"%PDF-")

    # User B cannot download User A's report even with token
    ctx["id"] = user_b
    assert client.get(download_url).status_code == 403
    assert client.get(f"/api/v1/reports/{report_id}/download").status_code == 404

    # User A exports data and deletes account -> old report link returns 404
    ctx["id"] = user_a
    export_res = client.get("/api/v1/privacy/export")
    assert export_res.status_code == 200
    assert len(export_res.json()["analysis_jobs"]) == 1
    assert len(export_res.json()["reports"]) == 1

    del_res = client.delete("/api/v1/privacy/account")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True
    assert client.get(download_url).status_code == 404


def test_finance_crud_dashboard_summary_and_csv_import_flow() -> None:
    client, _ = _build_test_client()
    tx_res = client.post(
        "/api/v1/transactions",
        json={
            "type": "income",
            "description": "Maaş",
            "amount_minor": 5_200_000,
            "currency": "TRY",
            "occurred_at": datetime(2026, 12, 1, 12, 0, tzinfo=UTC).isoformat(),
        },
    )
    assert tx_res.status_code == 201
    tx_id = tx_res.json()["id"]

    assert (
        client.patch(f"/api/v1/transactions/{tx_id}", json={"description": "Net Maaş"}).status_code
        == 200
    )
    summary = client.get("/api/v1/dashboard/summary")
    assert summary.status_code == 200
    assert summary.json()["total_income_minor"] == 5_200_000

    # Two-phase CSV import
    preview = client.post(
        "/api/v1/imports/preview",
        json={
            "filename": "test.csv",
            "csv_text": (
                "Tarih;Açıklama;Tutar\n05.12.2026;Market;-650,50\n06.12.2026;=SUM(1,2);-100,00\n"
            ),
            "mapping": {
                "date_column": "Tarih",
                "description_column": "Açıklama",
                "amount_column": "Tutar",
            },
        },
    )
    assert preview.status_code == 200
    preview_id = preview.json()["preview_id"]
    assert preview.json()["formula_warning_count"] == 1

    # Unconfirmed commit must be rejected
    assert (
        client.post(
            "/api/v1/imports/commit",
            json={"preview_id": preview_id, "confirmed": False},
        ).status_code
        == 400
    )

    committed = client.post(
        "/api/v1/imports/commit",
        json={"preview_id": preview_id, "confirmed": True},
    )
    assert committed.status_code == 200
    assert committed.json()["imported_count"] == 2
    assert len(client.get("/api/v1/imports").json()) == 1


def test_rate_limit_blocks_excess_analysis_requests() -> None:
    client, _ = _build_test_client()
    for _ in range(15):
        r = client.post("/api/v1/analysis", json={"text": "   "})
        assert r.status_code == 202
    blocked = client.post("/api/v1/analysis", json={"text": "   "})
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
    assert "Retry-After" in blocked.headers


def test_openapi_schema_lists_all_v1_routes() -> None:
    app = create_app(Settings(app_env="test"))
    paths = app.openapi()["paths"]
    for expected in (
        "/api/v1/health",
        "/api/v1/auth/me",
        "/api/v1/analysis",
        "/api/v1/analysis/{job_id}",
        "/api/v1/analysis/{job_id}/clarifications",
        "/api/v1/analysis/{job_id}/cancel",
        "/api/v1/transactions",
        "/api/v1/budgets",
        "/api/v1/goals",
        "/api/v1/dashboard/summary",
        "/api/v1/imports/preview",
        "/api/v1/imports/commit",
        "/api/v1/reports",
        "/api/v1/reports/{report_id}/download",
        "/api/v1/privacy/export",
        "/api/v1/privacy/account",
    ):
        assert expected in paths
