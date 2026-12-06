from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.conftest import signup


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register_login_and_me(client):
    h = signup(client)
    me = client.get("/api/v1/me", headers=h).json()
    assert me["email"] == "sam@example.com" and me["profile"]["stage"] == "student"
    r = client.post("/api/v1/auth/login", json={"email": "SAM@example.com", "password": "correct horse battery"})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"


def test_duplicate_email_and_wrong_password(client):
    signup(client)
    dup = client.post("/api/v1/auth/register", json={"email": "sam@example.com", "password": "another long one"})
    assert dup.status_code == 409
    bad = client.post("/api/v1/auth/login", json={"email": "sam@example.com", "password": "wrong password"})
    assert bad.status_code == 401
    ghost = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong password"})
    assert ghost.status_code == 401 and ghost.json() == bad.json()   # does not reveal who has an account


def test_password_rules(client):
    short = client.post("/api/v1/auth/register", json={"email": "a@example.com", "password": "short"})
    assert short.status_code == 422
    long = client.post("/api/v1/auth/register", json={"email": "a@example.com", "password": "x" * 73})
    assert long.status_code == 422
    bad_email = client.post("/api/v1/auth/register", json={"email": "not-an-email", "password": "long enough pw"})
    assert bad_email.status_code == 422


def test_login_is_rate_limited(settings):
    s = settings.model_copy(update={"auth_attempts_per_minute": 3})
    with TestClient(create_app(s)) as c:
        codes = [c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrong password"}).status_code
                 for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and codes[3:] == [429, 429]


@pytest.mark.parametrize("method,path", [
    ("get", "/api/v1/me"), ("get", "/api/v1/timeline"), ("put", "/api/v1/profile"),
    ("get", "/api/v1/employment"), ("get", "/api/v1/deadlines"), ("get", "/api/v1/notifications"),
    ("delete", "/api/v1/me"), ("get", "/api/v1/me/export"), ("post", "/api/v1/news/refresh"),
])
def test_login_required(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_bad_token_is_rejected(client):
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_token_from_another_secret_is_rejected(settings, client, auth):
    other = settings.model_copy(update={"secret_key": "z" * 40})
    with TestClient(create_app(other)) as c2:
        assert c2.get("/api/v1/me", headers=auth).status_code == 401


def test_profile_update_and_validation(client, auth):
    body = {"stage": "student", "program_end_date": "2026-12-15", "reminder_days": [1, 30, 7]}
    r = client.put("/api/v1/profile", headers=auth, json=body)
    assert r.status_code == 200 and r.json()["reminder_days"] == [30, 7, 1]
    assert r.json()["program_end_date"] == "2026-12-15"
    assert client.put("/api/v1/profile", headers=auth, json={"stage": "tourist"}).status_code == 422
    bad = {"stage": "post_opt", "opt_start_date": "2026-06-01", "opt_end_date": "2026-01-01"}
    assert client.put("/api/v1/profile", headers=auth, json=bad).status_code == 422
    assert client.put("/api/v1/profile", headers=auth, json={"reminder_days": [0]}).status_code == 422
    assert client.put("/api/v1/profile", headers=auth, json={"reminder_days": [400]}).status_code == 422


def test_timeline_for_a_student(client, auth):
    client.put("/api/v1/profile", headers=auth, json={"stage": "student", "program_end_date": "2026-12-15"})
    t = client.get("/api/v1/timeline", headers=auth, params={"as_of": "2026-11-26"}).json()
    keys = {d["key"]: d for d in t["deadlines"]}
    assert keys["opt-window-opens"]["due"] == "2026-09-16" and keys["opt-window-opens"]["urgency"] == "past"
    assert keys["opt-last-day"]["days_left"] == 79 and keys["opt-last-day"]["urgency"] == "later"
    assert t["next"]["key"] == "opt-last-day"         # milestones (program end) are not "next action"
    assert t["unemployment"] is None
    assert t["rules_as_of"] == "2026-11-26" and "not legal advice" in t["disclaimer"]
    assert {h["id"] for h in t["heads_up"]} >= {"opt-fee-nprm", "duration-of-status"}


def test_timeline_has_unemployment_counter(client, auth):
    client.put("/api/v1/profile", headers=auth, json={
        "stage": "post_opt", "opt_start_date": "2026-06-01", "opt_end_date": "2027-05-31"})
    r = client.post("/api/v1/employment", headers=auth,
                    json={"employer": "Acme", "start_date": "2026-07-01", "hours_per_week": 40})
    assert r.status_code == 201
    t = client.get("/api/v1/timeline", headers=auth, params={"as_of": "2026-08-01"}).json()
    u = t["unemployment"]
    assert u["used"] == 30 and u["limit"] == 90 and u["left"] == 60 and u["unemployed_today"] is False


def test_custom_deadlines_crud_and_done(client, auth):
    r = client.post("/api/v1/deadlines", headers=auth, json={"title": "Book travel signature", "due_date": "2026-12-20"})
    assert r.status_code == 201
    did = r.json()["id"]
    t = client.get("/api/v1/timeline", headers=auth, params={"as_of": "2026-12-10"}).json()
    mine = [d for d in t["deadlines"] if d["mine"]]
    assert mine[0]["title"] == "Book travel signature" and mine[0]["days_left"] == 10
    client.put(f"/api/v1/deadlines/{did}", headers=auth,
               json={"title": "Book travel signature", "due_date": "2026-12-20", "done": True})
    t2 = client.get("/api/v1/timeline", headers=auth, params={"as_of": "2026-12-10"}).json()
    assert not [d for d in t2["deadlines"] if d["mine"]]
    t3 = client.get("/api/v1/timeline", headers=auth, params={"as_of": "2026-12-10", "include_done": True}).json()
    assert [d for d in t3["deadlines"] if d["mine"]]
    assert client.delete(f"/api/v1/deadlines/{did}", headers=auth).status_code == 204
    assert client.get("/api/v1/deadlines", headers=auth).json() == []


def test_users_cannot_touch_each_others_rows(client, auth):
    did = client.post("/api/v1/deadlines", headers=auth, json={"title": "Mine", "due_date": "2026-12-20"}).json()["id"]
    eid = client.post("/api/v1/employment", headers=auth,
                      json={"employer": "Acme", "start_date": "2026-07-01"}).json()["id"]
    other = signup(client, "other@example.com")
    body = {"title": "x", "due_date": "2026-12-21"}
    assert client.put(f"/api/v1/deadlines/{did}", headers=other, json=body).status_code == 404
    assert client.delete(f"/api/v1/deadlines/{did}", headers=other).status_code == 404
    assert client.put(f"/api/v1/employment/{eid}", headers=other,
                      json={"employer": "x", "start_date": "2026-07-01"}).status_code == 404
    assert client.delete(f"/api/v1/employment/{eid}", headers=other).status_code == 404
    assert client.get("/api/v1/deadlines", headers=other).json() == []
    assert client.get("/api/v1/employment", headers=other).json() == []


def test_input_validation_on_rows(client, auth):
    assert client.post("/api/v1/employment", headers=auth, json={
        "employer": "A", "start_date": "2026-07-01", "end_date": "2026-06-01"}).status_code == 422
    assert client.post("/api/v1/employment", headers=auth, json={
        "employer": "A", "start_date": "2026-07-01", "hours_per_week": 200}).status_code == 422
    assert client.post("/api/v1/deadlines", headers=auth, json={"title": "", "due_date": "2026-07-01"}).status_code == 422
    assert client.post("/api/v1/deadlines", headers=auth, json={"title": "x", "due_date": "nope"}).status_code == 422


def test_export_and_delete_account(client, auth):
    client.put("/api/v1/profile", headers=auth, json={"stage": "student", "program_end_date": "2026-12-15"})
    client.post("/api/v1/deadlines", headers=auth, json={"title": "Mine", "due_date": "2026-12-20"})
    data = client.get("/api/v1/me/export", headers=auth).json()
    assert data["email"] == "sam@example.com" and data["deadlines"][0]["title"] == "Mine"
    assert "password" not in str(data).lower()
    assert client.delete("/api/v1/me", headers=auth).status_code == 204
    assert client.get("/api/v1/me", headers=auth).status_code == 401
    assert client.post("/api/v1/auth/login", json={
        "email": "sam@example.com", "password": "correct horse battery"}).status_code == 401
    # the same email can sign up again, so nothing was left behind
    signup(client)


def test_pathway_is_public(client):
    p = client.get("/api/v1/pathway").json()
    assert [s["id"] for s in p["steps"]] == ["student", "opt", "stem_opt", "h1b", "green_card"]
    assert all(s["sources"] for s in p["steps"])
    assert p["rules_as_of"] == "2026-11-26" and p["other_options"]["items"]


def test_news_is_public_and_filters(client, auth, settings):
    from app.models import NewsItem
    db = client.app.state.sessionmaker()
    db.add_all([
        NewsItem(document_number="a", title="OPT fees", doc_type="Proposed Rule", publication_date=date(2026, 10, 8),
                 html_url="https://x/a", topics="opt,fees", comments_close_on=date(2026, 11, 9)),
        NewsItem(document_number="b", title="H-1B selection", doc_type="Rule", publication_date=date(2025, 12, 29),
                 html_url="https://x/b", topics="h1b"),
    ])
    db.commit()
    r = client.get("/api/v1/news").json()
    assert [i["document_number"] for i in r["items"]] == ["a", "b"]      # newest first
    assert "Federal Register" in r["source"]
    assert all(i["affects_you"] is False for i in r["items"])            # not logged in
    assert [i["document_number"] for i in client.get("/api/v1/news?topic=h1b").json()["items"]] == ["b"]
    assert [i["document_number"] for i in client.get("/api/v1/news?status=proposed").json()["items"]] == ["a"]
    assert client.get("/api/v1/news?status=bogus").status_code == 422
    mine = client.get("/api/v1/news?mine=true", headers=auth).json()      # a student
    assert [i["document_number"] for i in mine["items"]] == ["a"]


def test_refresh_calls_sync_and_is_throttled(client, auth, monkeypatch):
    calls = []

    def fake_sync(db, settings):
        from app.news import set_meta
        from datetime import datetime, timezone
        calls.append(1)
        set_meta(db, "last_news_sync", datetime.now(timezone.utc).isoformat())
        db.commit()
        return {"fetched": 3, "new": 1}

    monkeypatch.setattr("app.routers.news.sync_news", fake_sync)
    assert client.post("/api/v1/news/refresh", headers=auth).json() == {"fetched": 3, "new": 1}
    again = client.post("/api/v1/news/refresh", headers=auth)
    assert again.status_code == 429 and len(calls) == 1


def test_production_needs_a_real_secret():
    with pytest.raises(RuntimeError):
        create_app(Settings(environment="production", _env_file=None))
    with pytest.raises(RuntimeError):
        create_app(Settings(environment="production", secret_key="short", _env_file=None))
    create_app(Settings(environment="production", secret_key="s" * 40, _env_file=None))


def test_security_headers(client):
    r = client.get("/api/v1/pathway")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"


def test_serves_built_frontend(settings, tmp_path):
    (tmp_path / "index.html").write_text("<h1>hello</h1>")
    s = settings.model_copy(update={"static_dir": str(tmp_path)})
    with TestClient(create_app(s)) as c:
        assert "hello" in c.get("/").text
        assert c.get("/api/v1/pathway").status_code == 200        # the API still wins


def test_routes_guide_is_public_and_complete(client):
    r = client.get("/api/v1/routes")
    assert r.status_code == 200
    d = r.json()
    ids = [x["id"] for x in d["routes"]]
    assert len(ids) == len(set(ids))
    assert {"eb1a", "eb1b", "eb1c", "niw", "perm", "marriage", "eb5", "dv", "o1"} <= set(ids)
    assert d["disclaimer"] and "legal advice" in d["disclaimer"]
    date.fromisoformat(d["last_reviewed"])
    group_ids = {g["id"] for g in d["groups"]}
    cols = [c["key"] for c in d["compare_columns"]]
    for x in d["routes"]:
        assert x["group"] in group_ids
        for field in ("name", "short", "fits", "requirements", "who_files", "steps", "timeline", "risks", "ask_a_lawyer"):
            assert x[field], (x["id"], field)
        assert set(x["compare"]) == set(cols), x["id"]
        assert x["sources"] and all(s["url"].startswith("https://") for s in x["sources"]), x["id"]
        date.fromisoformat(x["last_checked"])


def test_routes_marriage_warns_about_fraud_and_o1_is_not_a_green_card(client):
    by_id = {x["id"]: x for x in client.get("/api/v1/routes").json()["routes"]}
    assert any("fraud" in t.lower() for t in by_id["marriage"]["risks"])
    assert by_id["o1"]["group"] == "work_visa"
    assert all(x["group"] == "green_card" for k, x in by_id.items() if k != "o1")
