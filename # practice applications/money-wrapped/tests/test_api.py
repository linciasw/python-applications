"""Web API tests (FastAPI TestClient, no real server needed)."""

import pytest
from fastapi.testclient import TestClient

from money_wrapped.api import MAX_UPLOAD_BYTES, app
from money_wrapped.sample_data import generate_csv

client = TestClient(app)


@pytest.fixture(scope="module")
def sample_response():
    res = client.post("/api/sample")
    assert res.status_code == 200
    return res.json()


def test_health():
    assert client.get("/api/health").json()["ok"] is True


def test_front_end_is_served():
    res = client.get("/")
    assert res.status_code == 200 and "Money Wrapped" in res.text
    assert client.get("/app.js").status_code == 200
    assert client.get("/styles.css").status_code == 200
    assert client.get("/fonts/bricolage-grotesque.woff2").status_code == 200


def test_plotly_served_locally():
    res = client.get("/vendor/plotly.min.js")
    assert res.status_code == 200 and len(res.content) > 1_000_000


def test_sample_response_shape(sample_response):
    r = sample_response
    assert r["sample"] is True
    assert r["insights"]["personality"]["name"] == "Weekend Warrior"
    assert r["slides"][0]["key"] == "intro" and r["slides"][-1]["key"] == "outro"
    assert {"sankey", "heatmap", "weekday", "drift"} <= set(r["charts"])
    assert r["charts"]["sankey"]["data"]
    assert len(r["transactions"]) > 300


def test_upload_analyze():
    res = client.post("/api/analyze", files={"file": ("statement.csv", generate_csv(), "text/csv")})
    assert res.status_code == 200
    body = res.json()
    assert body["sample"] is False and body["parse_errors"] == []
    assert res.headers["cache-control"] == "no-store"


def test_upload_bad_file():
    res = client.post("/api/analyze", files={"file": ("x.csv", b"hello,world\n1,2\n", "text/csv")})
    assert res.status_code == 422
    assert "Couldn't read" in res.json()["detail"]


def test_upload_binary_rejected():
    res = client.post("/api/analyze", files={"file": ("s.pdf", b"%PDF\x00\x01\x02", "application/pdf")})
    assert res.status_code == 422 and "PDF" in res.json()["detail"]


def test_upload_too_big():
    big = b"a" * (MAX_UPLOAD_BYTES + 10)
    res = client.post("/api/analyze", files={"file": ("big.csv", big, "text/csv")})
    assert res.status_code == 413


def test_roast_and_card_are_stateless(sample_response):
    insights = sample_response["insights"]
    roast = client.post("/api/roast", json={"insights": insights, "tone": "savage"})
    assert roast.status_code == 200 and roast.json()["source"] == "template"
    card = client.post("/api/share-card", json={"insights": insights, "theme": "ocean"})
    assert card.status_code == 200 and card.headers["content-type"] == "image/png"
    assert card.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_roast_rejects_bad_tone(sample_response):
    res = client.post("/api/roast", json={"insights": sample_response["insights"], "tone": "nuclear"})
    assert res.status_code == 422
