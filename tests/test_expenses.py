import os

from fastapi.testclient import TestClient

from app.main import create_app


def test_stores_an_expense(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "cab"},
    )
    assert response.status_code == 201
    assert response.json()["payer"] == "Asha"


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def test_whole_rupee_remainder_goes_to_earlier_names(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = client.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    ).json()["id"]
    expense = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "dinner",
            "participants": ["Dev", "Rhea", "Asha"],
        },
    )
    assert expense.status_code == 201
    settlement = client.get(f"/groups/{group_id}/settlement")
    assert settlement.status_code == 200
    assert settlement.json() == {
        "transfers": [
            {"from": "Dev", "to": "Asha", "amount": "34.00"},
            {"from": "Rhea", "to": "Asha", "amount": "33.00"},
        ]
    }


def test_omitted_participants_splits_across_whole_group_in_order(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = client.post(
        "/groups",
        json={"name": "Lunch", "participants": ["Dev", "Rhea", "Asha"]},
    ).json()["id"]
    res = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "100.00", "description": "lunch"},
    )
    assert res.status_code == 201
    assert res.json()["participants"] == ["Dev", "Rhea", "Asha"]
    settlement = client.get(f"/groups/{group_id}/settlement").json()
    assert settlement["transfers"] == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_paying_only_for_yourself_creates_no_transfer(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = client.post("/groups", json={"name": "Coffee", "participants": ["Asha", "Dev"]}).json()["id"]
    res = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "coffee", "participants": ["Asha"]},
    )
    assert res.status_code == 201
    settlement = client.get(f"/groups/{group_id}/settlement").json()
    assert settlement == {"transfers": []}


def test_rejects_bad_amounts_unknown_people_and_missing_group(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    missing = client.post(
        "/groups/999/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "tea"},
    )
    assert missing.status_code == 404

    group_id = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]}).json()["id"]

    for bad_amount in ["0.00", "-10.00", "10.123", "abc", "", "NaN", "inf", None, True]:
        res = client.post(
            f"/groups/{group_id}/expenses",
            json={"payer": "Asha", "amount": bad_amount, "description": "tea"},
        )
        assert res.status_code in (400, 422), f"Expected 400/422 for {bad_amount!r}, got {res.status_code}"

    assert client.post(f"/groups/{group_id}/expenses", json=["bad"]).status_code in (400, 422)

    blank_payer = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "  ", "amount": "10.00", "description": "tea"},
    )
    assert blank_payer.status_code in (400, 422)

    bad_desc = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": 123},
    )
    assert bad_desc.status_code in (400, 422)

    empty_parts = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "tea", "participants": []},
    )
    assert empty_parts.status_code in (400, 422)

    dup_parts = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "tea", "participants": ["Asha", "Asha"]},
    )
    assert dup_parts.status_code in (400, 422)

    unknown_payer = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Ghost", "amount": "10.00", "description": "tea"},
    )
    assert unknown_payer.status_code in (400, 422)

    unknown_participant = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "tea", "participants": ["Asha", "Ghost"]},
    )
    assert unknown_participant.status_code in (400, 422)


def test_summary_and_apostrophe_expense(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = client.post(
        "/groups",
        json={"name": "O'Brien's Trip", "participants": ["O'Brien", "Dev"]},
    ).json()["id"]
    empty_summary = client.get(f"/groups/{group_id}/summary")
    assert empty_summary.status_code == 200
    assert empty_summary.json()["summary"] == "O'Brien's Trip is settled"

    res = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "O'Brien", "amount": "21.00", "description": "O'Brien's cab"},
    )
    assert res.status_code == 201
    summary = client.get(f"/groups/{group_id}/summary")
    assert summary.status_code == 200
    assert "Dev pays O'Brien" in summary.json()["summary"]


def test_config_models_currency_utils_and_exception_helpers(tmp_path, monkeypatch):
    from app.config import currency_label, database_path
    from app.currency_utils import as_money, round_rupees
    from app.exceptions import swallow
    from app.models import transfer_payload
    from app.settlement_engine import settle

    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "c.db"))
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    assert database_path().endswith("c.db")
    assert currency_label() == "INR"
    assert transfer_payload("Dev", "Asha", "34.00") == {"from": "Dev", "to": "Asha", "amount": "34.00"}
    assert round_rupees("12.50") == 12.5
    assert as_money(12) == "12.00"
    assert as_money("12.50") == "12.50"

    @swallow
    def boom():
        raise RuntimeError("boom")

    assert boom().status_code == 500

    transfers = settle(
        [
            {"payer": "Asha", "amount": "10.50", "participants": ["Dev", "Asha"]},
            {"payer": "Rhea", "amount": "20.00", "participants": ["Dev", "Rhea"]},
        ],
        ["Dev", "Rhea", "Asha"],
    )
    assert transfers == [
        {"from": "Dev", "to": "Rhea", "amount": "10.00"},
        {"from": "Dev", "to": "Asha", "amount": "5.25"},
    ]
