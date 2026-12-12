import os

from fastapi.testclient import TestClient

from app.main import create_app


def test_creates_a_group(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    response = client.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Friday dinner"


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def test_allows_apostrophe_in_names(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "O'Brien's Dinner", "participants": ["O'Brien", "Asha"]},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "O'Brien's Dinner"
    assert data["participants"] == ["O'Brien", "Asha"]

    fetched = client.get(f"/groups/{data['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["participants"] == ["O'Brien", "Asha"]


def test_missing_group_returns_404(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.get("/groups/999").status_code == 404
    assert client.get("/groups/999/settlement").status_code == 404
    assert client.get("/groups/999/summary").status_code == 404


def test_rejects_blank_or_duplicate_names_and_bad_body(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.post("/groups", json=["not", "a", "dict"]).status_code in (400, 422)

    blank_group = client.post("/groups", json={"name": "   ", "participants": ["Asha"]})
    assert blank_group.status_code in (400, 422)

    blank_person = client.post("/groups", json={"name": "Trip", "participants": ["Asha", " "]})
    assert blank_person.status_code in (400, 422)

    duplicate = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Asha"]})
    assert duplicate.status_code in (400, 422)

    empty_people = client.post("/groups", json={"name": "Trip", "participants": []})
    assert empty_people.status_code in (400, 422)
