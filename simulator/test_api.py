from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_lists_the_scenarios():
    response = client.get("/scenarios")
    assert response.status_code == 200
    names = {item["name"] for item in response.json()}
    assert {"gateway_timeout", "uncertain_payment", "order_delay"} <= names
    assert all(item["label"] for item in response.json())


def test_unknown_scenario_is_a_404_in_the_standard_format():
    response = client.post("/scenarios/nope/run")
    assert response.status_code == 404
    assert response.json()["code"] == "scenario_not_found"