import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "UP"}


@pytest.mark.parametrize("path", ["/analyze", "/reports"])
def test_미구현_기능은_성공으로_답하지_않는다(path: str) -> None:
    assert client.post(path).status_code == 501
