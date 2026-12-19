from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ask_api_preserves_financial_value_as_string():
    precise_value = "123456789.123456789123"

    graph_result = {
        "answer": f"Revenue: {precise_value} USD",
        "sources": [
            {
                "metric": "Revenue",
                "value": precise_value,
                "currency": "USD",
            }
        ],
    }

    with patch(
        "app.main.research_graph.invoke",
        return_value=graph_result,
    ):
        response = client.post(
            "/ask",
            json={"question": "What is the revenue?"},
        )

    assert response.status_code == 200

    data = response.json()

    assert data["sources"][0]["value"] == precise_value
    assert isinstance(data["sources"][0]["value"], str)
    assert precise_value in data["answer"]
