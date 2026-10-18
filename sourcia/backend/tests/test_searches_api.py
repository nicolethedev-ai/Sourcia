from uuid import uuid4

JD = "Senior AI Engineer, 3+ years Python, LLM experience."


def test_start_then_confirm(api):
    client, calls = api
    r = client.post("/searches", json={"text": JD})
    assert r.status_code == 201
    assert r.json()["status"] == "awaiting_confirmation"
    search_id = r.json()["search_id"]

    done = client.post(f"/searches/{search_id}/confirm", json={"approve": True}).json()
    assert done["status"] == "done"
    assert done["ranking"][0]["full_name"] == "A"

    again = client.post(f"/searches/{search_id}/confirm", json={"approve": True})
    assert again.status_code == 409


def test_unknown_search_is_404(api):
    client, _ = api
    assert client.get(f"/searches/{uuid4()}").status_code == 404


def test_invalid_edit_is_rejected_before_resuming(api):
    client, calls = api
    search_id = client.post("/searches", json={"text": JD}).json()["search_id"]
    bad = {"approve": True, "extraction": {"min_years_experience": "abc"}}
    assert client.post(f"/searches/{search_id}/confirm", json=bad).status_code == 422
    assert "retrieve" not in calls
    # luồng vẫn còn chờ xác nhận
    assert client.get(f"/searches/{search_id}").json()["status"] == "awaiting_confirmation"