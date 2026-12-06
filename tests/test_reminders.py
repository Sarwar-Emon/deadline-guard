from datetime import date

from app.models import NewsItem, Notification
from app.reminders import parse_days, run_reminders
from tests.conftest import signup


class FakeMailer:
    def __init__(self):
        self.sent = []

    def send(self, to, subject, body):
        self.sent.append((to, subject, body))
        return True


def notes(client):
    db = client.app.state.sessionmaker()
    return db, db.query(Notification).order_by(Notification.id).all()


def test_parse_days():
    assert parse_days("30,7,1") == [30, 7, 1]
    assert parse_days("1, 7 ,x,0,999,7") == [7, 1]
    assert parse_days("") == []


def test_deadline_reminder_created_once(client, auth):
    client.put("/api/v1/profile", headers=auth, json={
        "stage": "student", "program_end_date": "2026-12-15", "reminder_days": [30, 7, 1]})
    db = client.app.state.sessionmaker()
    # OPT last day = 2027-02-13; 30 days before = 2027-01-14
    r1 = run_reminders(db, date(2027, 1, 14))
    assert r1["notifications"] >= 1
    titles = [n.title for n in db.query(Notification)]
    assert any(t.startswith("30 days to go: Last day for USCIS to receive your OPT application") for t in titles)
    r2 = run_reminders(db, date(2027, 1, 14))                  # same day again: nothing new
    assert r2["notifications"] == 0
    r3 = run_reminders(db, date(2027, 2, 6))                   # 7 days before
    assert r3["notifications"] >= 1


def test_no_reminder_on_other_days(client, auth):
    client.put("/api/v1/profile", headers=auth, json={
        "stage": "student", "program_end_date": "2026-12-15", "reminder_days": [30, 7, 1]})
    db = client.app.state.sessionmaker()
    assert run_reminders(db, date(2027, 1, 20))["notifications"] == 0


def test_email_only_when_the_user_opted_in(client, auth):
    body = {"stage": "student", "program_end_date": "2026-12-15", "reminder_days": [30], "email_reminders": False}
    client.put("/api/v1/profile", headers=auth, json=body)
    db = client.app.state.sessionmaker()
    m = FakeMailer()
    run_reminders(db, date(2027, 1, 14), m)
    assert m.sent == [] and db.query(Notification).count() >= 1       # in-app only

    client.put("/api/v1/profile", headers=auth, json={**body, "email_reminders": True, "reminder_days": [29]})
    run_reminders(db, date(2027, 1, 15), m)
    assert m.sent and m.sent[0][0] == "sam@example.com" and "Deadline Guard" in m.sent[0][1]


def test_custom_deadline_reminder_skips_done(client, auth):
    client.put("/api/v1/profile", headers=auth, json={"stage": "green_card", "reminder_days": [7]})
    a = client.post("/api/v1/deadlines", headers=auth, json={"title": "Call lawyer", "due_date": "2026-12-20"}).json()
    client.post("/api/v1/deadlines", headers=auth, json={"title": "Done thing", "due_date": "2026-12-20", "done": True})
    db = client.app.state.sessionmaker()
    run_reminders(db, date(2026, 12, 13))
    titles = [n.title for n in db.query(Notification)]
    assert titles == ["7 days to go: Call lawyer"]


def test_news_and_comment_notifications_match_the_stage(client, auth):
    client.put("/api/v1/profile", headers=auth, json={"stage": "student", "reminder_days": [30]})
    db = client.app.state.sessionmaker()
    db.add_all([
        NewsItem(document_number="opt1", title="OPT fees", abstract="Fees for OPT.", doc_type="Proposed Rule",
                 publication_date=date(2026, 11, 20), html_url="https://x/opt", topics="opt,fees",
                 comments_close_on=date(2026, 11, 28)),
        NewsItem(document_number="gc1", title="Green card change", abstract="PERM.", doc_type="Rule",
                 publication_date=date(2026, 11, 20), html_url="https://x/gc", topics="green_card"),
        NewsItem(document_number="old", title="Old OPT news", abstract="", doc_type="Rule",
                 publication_date=date(2026, 5, 1), html_url="https://x/old", topics="opt"),
    ])
    db.commit()
    run_reminders(db, date(2026, 11, 26))
    titles = sorted(n.title for n in db.query(Notification))
    assert titles == ["Proposed rule: OPT fees", "Public comments close in 2 days: OPT fees"]
    assert run_reminders(db, date(2026, 11, 26))["notifications"] == 0


def test_notification_endpoints(client, auth):
    client.put("/api/v1/profile", headers=auth, json={
        "stage": "student", "program_end_date": "2026-12-15", "reminder_days": [30]})
    db = client.app.state.sessionmaker()
    run_reminders(db, date(2027, 1, 14))
    r = client.get("/api/v1/notifications", headers=auth).json()
    assert r["unread"] >= 1
    nid = r["items"][0]["id"]
    assert client.post(f"/api/v1/notifications/{nid}/read", headers=auth).status_code == 204
    assert client.get("/api/v1/notifications", headers=auth).json()["unread"] == r["unread"] - 1
    other = signup(client, "other@example.com")
    assert client.post(f"/api/v1/notifications/{nid}/read", headers=other).status_code == 404
    assert client.get("/api/v1/notifications", headers=other).json() == {"items": [], "unread": 0}
    assert client.post("/api/v1/notifications/read-all", headers=auth).status_code == 204
    assert client.get("/api/v1/notifications", headers=auth).json()["unread"] == 0
