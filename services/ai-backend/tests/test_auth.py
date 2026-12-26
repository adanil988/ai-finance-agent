"""Security tests for FastAPI Supabase JWT verification."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.security.auth import SupabaseJWTVerifier


def _generate_rsa_pair() -> tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def _make_token(
    private_key: rsa.RSAPrivateKey,
    *,
    sub: str = "11111111-2222-4333-8444-555555555555",
    email: str = "demo@example.invalid",
    role: str = "authenticated",
    aud: str = "authenticated",
    expires_delta: timedelta = timedelta(minutes=15),
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": sub,
        "email": email,
        "role": role,
        "aud": aud,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, private_key, algorithm="RS256")


def _build_test_client(public_key: rsa.RSAPublicKey) -> TestClient:
    app = create_app(Settings(app_env="test", supabase_url="https://example.supabase.co"))
    app.state.jwt_verifier = SupabaseJWTVerifier(
        jwks_url="https://example.supabase.co/auth/v1/.well-known/jwks.json",
        key_resolver=lambda _token: public_key,
    )
    return TestClient(app)


def test_me_requires_authorization_header() -> None:
    _, pub = _generate_rsa_pair()
    client = _build_test_client(pub)

    res = client.get("/api/v1/auth/me")

    assert res.status_code == 401
    body = res.json()
    assert body["error"]["code"] == "UNAUTHORIZED"
    assert "Traceback" not in res.text


def test_me_rejects_malformed_and_wrong_signature_tokens() -> None:
    priv_a, pub_a = _generate_rsa_pair()
    priv_b, _ = _generate_rsa_pair()
    client = _build_test_client(pub_a)

    malformed = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert malformed.status_code == 401
    assert "not-a-real-jwt" not in malformed.text

    wrong_sig_token = _make_token(priv_b)
    wrong_sig = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {wrong_sig_token}"},
    )
    assert wrong_sig.status_code == 401
    assert wrong_sig_token not in wrong_sig.text

    expired_token = _make_token(priv_a, expires_delta=timedelta(minutes=-5))
    expired = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired.status_code == 401


def test_me_returns_verified_user_identity_for_valid_jwt() -> None:
    priv, pub = _generate_rsa_pair()
    client = _build_test_client(pub)
    user_id = "11111111-2222-4333-8444-555555555555"
    token = _make_token(priv, sub=user_id, email="test@example.invalid")

    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert res.status_code == 200
    body = res.json()
    assert UUID(body["user_id"]) == UUID(user_id)
    assert body["email"] == "test@example.invalid"
    assert body["role"] == "authenticated"


def test_me_rejects_non_authenticated_role_claim() -> None:
    priv, pub = _generate_rsa_pair()
    client = _build_test_client(pub)
    token = _make_token(priv, role="anon")

    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert res.status_code == 403
    assert res.json()["error"]["code"] == "FORBIDDEN"
