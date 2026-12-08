from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["name"] == "AVEN API"


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_chat_route_is_registered_but_model_not_connected():
    response = client.post("/v1/chat", json={"message": "Hello AVEN"})
    assert response.status_code == 501
