import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import Base, get_db
from app.main import app

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)


def override_get_db():
    with TestingSession() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_database(monkeypatch):
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    monkeypatch.setenv("AVEN_AUTH_SECRET", "test-secret-that-is-at-least-32-characters-long")
    yield


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["name"] == "AVEN API"
    assert response.json()["version"] == "0.4.0"


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_models_endpoint_reports_aven_transformer():
    response = client.get("/v1/models")
    assert response.status_code == 200
    model = response.json()["data"][0]
    assert model["id"] == "aven-tiny-transformer"
    assert model["ownership"] == "AVEN"
    assert model["architecture"] == "character-level decoder-only Transformer"


def test_tools_catalog_lists_active_tools():
    response = client.get("/v1/tools")
    assert response.status_code == 200
    tools = response.json()["data"]
    assert [tool["id"] for tool in tools] == ["calculator", "unit_converter", "currency_converter"]
    assert all(tool["status"] == "active" for tool in tools)
    assert all(tool["endpoint"].startswith("/v1/tools/") for tool in tools)


def test_chat_explains_missing_checkpoint():
    response = client.post("/v1/chat", json={"message": "Hello AVEN"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "MODEL_NOT_CONFIGURED"


def test_chat_rejects_empty_message():
    response = client.post("/v1/chat", json={"message": ""})
    assert response.status_code == 422


def test_register_login_and_current_user():
    registration = client.post(
        "/v1/auth/register",
        json={"email": "User@example.com", "password": "a-long-test-password"},
    )
    assert registration.status_code == 201
    body = registration.json()
    assert body["user"]["email"] == "user@example.com"
    assert body["token_type"] == "bearer"
    assert "password" not in body
    assert "password_hash" not in body

    profile = client.get(
        "/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert profile.status_code == 200
    assert profile.json()["id"] == body["user"]["id"]

    login = client.post(
        "/v1/auth/login",
        json={"email": "user@example.com", "password": "a-long-test-password"},
    )
    assert login.status_code == 200


def test_duplicate_email_is_rejected():
    payload = {"email": "user@example.com", "password": "a-long-test-password"}
    assert client.post("/v1/auth/register", json=payload).status_code == 201
    duplicate = client.post("/v1/auth/register", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "EMAIL_ALREADY_REGISTERED"


def test_wrong_password_and_missing_auth_are_rejected():
    client.post(
        "/v1/auth/register",
        json={"email": "user@example.com", "password": "a-long-test-password"},
    )
    wrong = client.post(
        "/v1/auth/login",
        json={"email": "user@example.com", "password": "wrong-password"},
    )
    assert wrong.status_code == 401
    assert client.get("/v1/auth/me").status_code == 401


def test_registration_requires_strong_password_length():
    response = client.post(
        "/v1/auth/register",
        json={"email": "user@example.com", "password": "short"},
    )
    assert response.status_code == 422



def test_currency_converter_uses_daily_rate(monkeypatch):
    from app import main as api

    monkeypatch.setattr(api, "fetch_currency_rates", lambda base: {
        "result": "success",
        "base_code": base,
        "rates": {"NGN": 1500.0},
        "time_last_update_utc": "Mon, 28 Dec 2026 00:00:01 +0000",
    })
    response = client.post(
        "/v1/tools/currency-convert",
        json={"amount": 2, "from_currency": "usd", "to_currency": "ngn"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["converted_amount"] == 3000.0
    assert body["exchange_rate"] == 1500.0
    assert body["from_currency"] == "USD"
    assert body["to_currency"] == "NGN"
    assert body["rate_source"] == "ExchangeRate-API Open Access (daily rates)"


def test_currency_converter_rejects_invalid_currency_code():
    response = client.post(
        "/v1/tools/currency-convert",
        json={"amount": 10, "from_currency": "US", "to_currency": "NGN"},
    )
    assert response.status_code == 422


def test_currency_converter_rejects_unsupported_currency(monkeypatch):
    from app import main as api

    monkeypatch.setattr(api, "fetch_currency_rates", lambda base: {
        "result": "success", "base_code": base, "rates": {},
    })
    response = client.post(
        "/v1/tools/currency-convert",
        json={"amount": 10, "from_currency": "USD", "to_currency": "XYZ"},
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "UNSUPPORTED_CURRENCY"



def test_chat_uses_gemini_when_configured(monkeypatch):
    from app import main as api

    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setattr(api, "gemini_reply", lambda message: "The answer is 42.")
    response = client.post("/v1/chat", json={"message": "What is 6 times 7?"})
    assert response.status_code == 200
    assert response.json()["assistant"] == "The answer is 42."
    assert response.json()["status"] == "generated"


def test_gemini_tool_dispatcher_calculates_without_model_runtime():
    from app.main import _run_gemini_tool

    result = _run_gemini_tool("calculate", {"expression": "480000 * 0.25"})
    assert result["result"] == 120000.0


def test_gemini_tool_dispatcher_rejects_unknown_tools():
    from app.main import _run_gemini_tool

    result = _run_gemini_tool("delete_everything", {})
    assert "error" in result
