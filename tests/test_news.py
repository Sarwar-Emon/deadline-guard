from datetime import date

import httpx
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.db import init_db, make_engine
from app.models import NewsItem
from app.news import affects_stage, news_view, sync_news, tag_topics

DOCS = {
    "results": [
        {"document_number": "2026-20660", "title": "Optional Practical Training Fees",
         "abstract": "DHS proposes fees for F-1 students who apply for Optional Practical Training.",
         "type": "Proposed Rule", "agencies": [{"name": "Homeland Security Department"}],
         "publication_date": "2026-10-08", "html_url": "https://www.federalregister.gov/d/2026-20660",
         "pdf_url": "https://www.govinfo.gov/x.pdf", "comments_close_on": "2026-11-09", "effective_on": None},
        {"document_number": "2026-99999", "title": "Rules for tomato imports", "abstract": "About tomatoes.",
         "type": "Rule", "agencies": [{"name": "Agriculture Department"}],
         "publication_date": "2026-10-09", "html_url": "https://www.federalregister.gov/d/2026-99999",
         "comments_close_on": None, "effective_on": None},
        {"document_number": "2026-11111", "title": "Weighted Selection Process for H-1B", "abstract": None,
         "type": "Rule", "agencies": [{"raw_name": "DEPARTMENT OF HOMELAND SECURITY"}],
         "publication_date": "2025-12-29", "html_url": "https://www.federalregister.gov/d/2026-11111",
         "comments_close_on": None, "effective_on": "2026-02-27"},
        {"document_number": "", "title": "Broken record", "publication_date": "2026-01-01", "html_url": "x"},
    ],
    "next_page_url": None,
}


def make_db():
    engine = make_engine("sqlite://")
    init_db(engine)
    return sessionmaker(engine, expire_on_commit=False)()


def settings():
    return Settings(_env_file=None, fr_base_url="https://fr.test/api/v1")


def test_tagging():
    assert "opt" in tag_topics("Optional Practical Training Fees", "")
    assert "fees" in tag_topics("Optional Practical Training Fees", "")
    assert tag_topics("Rules for tomato imports", "fees on tomatoes") == []      # fees alone is not a topic
    assert "h1b" in tag_topics("Weighted Selection Process for Registrants Filing H-1B", "")
    assert "stem_opt" in tag_topics("STEM OPT extension", "")
    assert "green_card" in tag_topics("Adjustment of status filing", "")
    assert tag_topics("The STEM education grant", "science classes") == []       # not about STEM OPT


def test_affects_stage_ignores_fees_only_match():
    assert affects_stage(["opt", "fees"], "student")
    assert not affects_stage(["h1b", "fees"], "student")
    assert affects_stage(["h1b", "fees"], "post_opt")
    assert not affects_stage(["fees"], "green_card")


def test_sync_stores_only_relevant_documents_and_dedupes():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=DOCS)

    db = make_db()
    client = httpx.Client(transport=httpx.MockTransport(handler))
    stats = sync_news(db, settings(), today=date(2026, 11, 26), client=client)
    assert stats["errors"] == 0 and stats["new"] == 2 and stats["skipped"] == 2
    rows = db.scalars(select(NewsItem)).all()
    assert {r.document_number for r in rows} == {"2026-20660", "2026-11111"}
    assert len(calls) >= 5                                    # one call for each search term
    q = str(calls[0].url)
    assert "conditions%5Bterm%5D" in q and "conditions%5Btype%5D%5B%5D=PRORULE" in q
    assert "conditions%5Bpublication_date%5D%5Bgte%5D=2026-06-29" in q   # 150 days back
    opt = next(r for r in rows if r.document_number == "2026-20660")
    assert opt.comments_close_on == date(2026, 11, 9)
    assert opt.agencies == "Homeland Security Department"

    # second run updates, does not duplicate
    stats2 = sync_news(db, settings(), today=date(2026, 11, 26), client=client)
    assert stats2["new"] == 0 and stats2["updated"] == 2
    assert len(db.scalars(select(NewsItem)).all()) == 2


def test_sync_survives_a_failing_search():
    state = {"n": 0}

    def handler(request):
        state["n"] += 1
        if state["n"] == 1:
            return httpx.Response(500)
        return httpx.Response(200, json=DOCS)

    db = make_db()
    stats = sync_news(db, settings(), today=date(2026, 11, 26),
                      client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert stats["errors"] == 1 and stats["new"] == 2


def test_sync_survives_total_outage():
    def handler(request):
        raise httpx.ConnectError("offline")

    db = make_db()
    stats = sync_news(db, settings(), today=date(2026, 11, 26),
                      client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert stats["errors"] == 5 and stats["new"] == 0


def test_news_view_comment_countdown():
    db = make_db()
    handler = lambda r: httpx.Response(200, json=DOCS)
    sync_news(db, settings(), today=date(2026, 11, 26), client=httpx.Client(transport=httpx.MockTransport(handler)))
    item = db.scalar(select(NewsItem).where(NewsItem.document_number == "2026-20660"))
    open_view = news_view(item, date(2026, 11, 2), "student")
    assert open_view["status"] == "proposed" and open_view["comment_open"] is True
    assert open_view["days_to_comment_close"] == 7 and open_view["affects_you"] is True
    closed = news_view(item, date(2026, 11, 26), "green_card")
    assert closed["comment_open"] is False and closed["days_to_comment_close"] is None
    assert closed["affects_you"] is False
    assert news_view(item, date(2026, 11, 2), None)["affects_you"] is False
