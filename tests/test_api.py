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


def test_chat_explains_missing_gemini_configuration(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    from app.gemini import GeminiError
    import app.main as main_module

    def missing_key(message, history=None):
        raise GeminiError(
            "AI_PROVIDER_NOT_CONFIGURED",
            "Add GEMINI_API_KEY to the backend environment.",
            503,
        )

    monkeypatch.setattr(main_module, "generate_reply", missing_key)
    response = client.post("/v1/chat", json={"message": "Hello AVEN"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "AI_PROVIDER_NOT_CONFIGURED"


def test_chat_uses_gemini_reply_and_history(monkeypatch):
    import app.main as main_module
    received = {}

    def fake_reply(message, history=None):
        received["message"] = message
        received["history"] = history
        return "Hello. I'm AVEN, powered by Gemini."

    monkeypatch.setattr(main_module, "generate_reply", fake_reply)
    response = client.post(
        "/v1/chat",
        json={
            "message": "Who are you?",
            "conversation_id": "test-conversation",
            "history": [{"role": "user", "content": "Hello"}],
        },
    )
    assert response.status_code == 200
    assert response.json()["assistant"] == "Hello. I'm AVEN, powered by Gemini."
    assert response.json()["conversation_id"] == "test-conversation"
    assert received["message"] == "Who are you?"
    assert received["history"] == [{"role": "user", "content": "Hello"}]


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
