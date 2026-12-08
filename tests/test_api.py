from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["name"] == "AVEN API"
    assert response.json()["version"] == "0.3.0"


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


def test_chat_explains_missing_checkpoint():
    response = client.post("/v1/chat", json={"message": "Hello AVEN"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "MODEL_NOT_CONFIGURED"


def test_chat_rejects_empty_message():
    response = client.post("/v1/chat", json={"message": ""})
    assert response.status_code == 422
