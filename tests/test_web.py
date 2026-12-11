import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from batchshift.web import REQUEST_LIMIT, create_app


@pytest.fixture
def client(tmp_path):
    return create_app(tmp_path / "reports.db").test_client()


def test_demo_end_to_end(client):
    assert client.get("/").status_code == 200
    response = client.post("/api/demo", json={})
    assert response.status_code == 201
    report = response.json
    assert report["alerts"] == 3
    assert report["reference_rows"] == 160
    assert report["current_rows"] == 120
    assert len(report["features"]) == 5
    assert client.get(response.headers["Location"]).json == report
    assert client.get("/api/reports").json["reports"][0]["id"] == report["id"]
    html = client.get("/reports/" + report["id"])
    assert b"Last-mile delivery" in html.data
    assert "frame-ancestors 'none'" in html.headers["Content-Security-Policy"]


def test_persistence_and_data_minimization(tmp_path):
    path = tmp_path / "store.db"
    client = create_app(path).test_client()
    r = client.post(
        "/api/reports",
        json={
            "reference": "name\nPRIVATE_ROW_314",
            "current": "name\nPRIVATE_ROW_985",
            "title": "<tag> review",
        },
    )
    assert r.status_code == 201
    reopened = create_app(path).test_client()
    assert reopened.get(r.headers["Location"]).json == r.json
    assert b"&lt;tag&gt;" in reopened.get("/").data
    assert b"PRIVATE_ROW_" not in path.read_bytes()


@pytest.mark.parametrize(
    "payload",
    [None, [], {}, {"secret": 1}, {"title": 7}, {"title": "  "}, {"title": "a\nb"}],
)
def test_invalid_request_does_not_write(client, payload):
    import json

    response = client.post(
        "/api/reports", data=json.dumps(payload), content_type="application/json"
    )
    assert response.status_code == 422
    assert client.get("/api/reports").json == {"reports": []}


def test_http_boundaries(client):
    nested = "[" * 2000 + "]" * 2000
    assert (
        client.post(
            "/api/demo", data=nested, content_type="application/json"
        ).status_code
        in {400, 422}  # Decoder depth limits differ between Python builds.
    )
    assert client.post("/api/demo", data={}).status_code == 415
    assert (
        client.post("/api/demo", data="{", content_type="application/json").status_code
        == 400
    )
    assert (
        client.post(
            "/api/demo", json={}, headers={"Origin": "https://elsewhere.test"}
        ).status_code
        == 403
    )
    assert client.get("/", headers={"Host": "other.test"}).status_code == 400
    assert client.get("/api/reports/missing").status_code == 404
    assert client.get("/reports/missing").status_code == 404
    assert (
        client.post(
            "/api/demo",
            data=b" " * (REQUEST_LIMIT + 1),
            content_type="application/json",
        ).status_code
        == 413
    )


def test_concurrent_writes_and_history_bound(tmp_path):
    path = tmp_path / "reports.db"
    app = create_app(path)

    def insert(index):
        with app.test_client() as client:
            response = client.post(
                "/api/reports",
                json={
                    "reference": "x\n1",
                    "current": "x\n2",
                    "title": str(index),
                },
            )
            assert response.status_code == 201
            return response.json["id"]

    with ThreadPoolExecutor(max_workers=4) as workers:
        ids = list(workers.map(insert, range(24)))
    assert len(set(ids)) == 24
    assert len(app.test_client().get("/api/reports").json["reports"]) == 20
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM reports").fetchone()[0] == 24
