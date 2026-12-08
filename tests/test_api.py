from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["name"] == "AVEN API"
    assert response.json()["version"] == "0.2.0"


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_models_endpoint_reports_unconfigured_aven_model():
    response = client.get("/v1/models")
    assert response.status_code == 200
    model = response.json()["data"][0]
    assert model["id"] == "aven-foundation-model"
    assert model["status"] == "not_configured"
    assert model["ownership"] == "AVEN"


def test_chat_returns_clear_error_until_model_is_connected():
    response = client.post("/v1/chat", json={"message": "Hello AVEN"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "MODEL_NOT_CONFIGURED"


def test_chat_rejects_empty_message():
    response = client.post("/v1/chat", json={"message": ""})
    assert response.status_code == 422
