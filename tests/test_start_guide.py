import json
from datetime import date
from pathlib import Path

from app.rules.start_guide import build_start_plan, step_status

STEPS = json.loads((Path(__file__).resolve().parent.parent / "app" / "content" / "start.json").read_text())["steps"]
TERM = date(2027, 8, 20)


def plan(term=TERM, today=date(2026, 11, 26), path="bachelor"):
    return {s["id"]: s for s in build_start_plan(STEPS, path, term, today)}


def test_dates_count_back_from_the_term_start():
    p = plan()
    assert p["plan"]["start_by"] == date(2026, 2, 20)       # 18 months before
    assert p["plan"]["finish_by"] == date(2026, 5, 20)      # 15 months before
    assert p["english"]["finish_by"] == date(2026, 10, 20)  # 10 months before
    assert p["visa"]["start_by"] == date(2027, 4, 20)
    assert p["arrive"]["finish_by"] == TERM


def test_earliest_entry_is_30_days_before_start():
    assert plan()["arrive"]["key_date"]["date"] == date(2027, 7, 21)
    assert plan()["visa"]["key_date"] is None


def test_status_and_days_left():
    assert step_status(date(2026, 1, 1), date(2026, 3, 1), date(2026, 4, 1)) == "past"
    assert step_status(date(2026, 1, 1), date(2026, 3, 1), date(2026, 3, 1)) == "now"
    assert step_status(date(2026, 1, 1), date(2026, 3, 1), date(2025, 12, 31)) == "later"
    p = plan()
    assert p["plan"]["status"] == "past" and p["plan"]["days_to_finish"] < 0
    assert p["documents"]["status"] == "past"      # finished 2026-11-20
    assert p["apply"]["status"] == "now"           # 2026-10-20 to 2026-12-20
    assert p["visa"]["status"] == "later" and p["visa"]["days_to_finish"] > 0


def test_short_runway_makes_early_steps_past_not_an_error():
    p = plan(term=date(2027, 1, 15))
    assert p["plan"]["status"] == "past"
    assert p["arrive"]["status"] in ("later", "now")


def test_path_notes_follow_the_path():
    b, m = plan(path="bachelor"), plan(path="master")
    assert any("SSC" in t for t in b["documents"]["path_notes"])
    assert not any("SSC" in t for t in m["documents"]["path_notes"])
    assert any("assistantship" in t for t in m["shortlist"]["path_notes"])


def test_no_date_means_no_dates():
    p = {s["id"]: s for s in build_start_plan(STEPS, "master", None, date(2026, 11, 26))}
    assert all(s["start_by"] is None and s["status"] is None for s in p.values())


def test_content_is_complete_and_ordered():
    ids = [s["id"] for s in STEPS]
    assert ids == ["plan", "shortlist", "english", "other_tests", "documents", "apply", "i20", "sevis", "visa", "arrive"]
    starts = [s["start_months_before"] for s in STEPS]
    assert starts == sorted(starts, reverse=True)           # steps run from early to late
    for s in STEPS:
        assert s["start_months_before"] >= s["finish_months_before"] >= 0
        assert s["you_do"] and s["watch_out"] and s["summary"], s["id"]
        assert s["sources"] and all(x["url"].startswith("https://") for x in s["sources"]), s["id"]
        assert set(s["path_notes"]) == {"bachelor", "master"}, s["id"]
        date.fromisoformat(s["last_checked"])


def test_api_public_with_and_without_a_date(client):
    r = client.get("/api/v1/start-guide?path=master")
    assert r.status_code == 200
    d = r.json()
    assert d["path"] == "master" and d["term_start"] is None and len(d["steps"]) == 10
    assert d["disclaimer"] and "legal advice" in d["disclaimer"]
    r = client.get("/api/v1/start-guide?path=bachelor&term_start=2027-08-20&as_of=2026-11-26")
    d = r.json()
    by = {s["id"]: s for s in d["steps"]}
    assert by["documents"]["start_by"] == "2026-08-20" and by["documents"]["status"] == "past"
    assert by["apply"]["status"] == "now"
    assert by["arrive"]["key_date"]["date"] == "2027-07-21"


def test_api_rejects_bad_input(client):
    assert client.get("/api/v1/start-guide?path=phd").status_code == 422
    assert client.get("/api/v1/start-guide?term_start=2020-01-01&as_of=2026-11-26").status_code == 422
    assert client.get("/api/v1/start-guide?term_start=2040-01-01&as_of=2026-11-26").status_code == 422
    assert client.get("/api/v1/start-guide?term_start=not-a-date").status_code == 422
