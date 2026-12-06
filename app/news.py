"""Official news about student, work and green card rules.

Source: the Federal Register API (free, no key) published by the US government.
We search a few terms, keep only documents that match a topic, and store them.
"""
import logging
import re
from datetime import date, datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings
from .models import Meta, NewsItem

log = logging.getLogger("deadline_guard.news")

SEARCH_TERMS = [
    '"Optional Practical Training"',
    '"F-1" students',
    '"nonimmigrant students"',
    '"H-1B"',
    '"adjustment of status" "employment-based"',
]
DOC_TYPES = ["RULE", "PRORULE", "NOTICE", "PRESDOCU"]
FIELDS = ["document_number", "title", "abstract", "type", "agencies", "publication_date",
          "html_url", "pdf_url", "comments_close_on", "effective_on"]

TOPIC_PATTERNS = {
    "opt": r"optional practical training|\bOPT\b|practical training",
    "stem_opt": r"STEM OPT|STEM extension|STEM-designated|designated degree program|STEM degree",
    "f1_status": (r"\bF-1\b|\bF-2\b|academic students|duration of status|\bSEVIS\b|"
                  r"student and exchange visitor|nonimmigrant students|exchange visitors|"
                  r"international students|foreign students"),
    "h1b": r"H-1B|\bH-4\b|specialty occupation",
    "green_card": (r"adjustment of status|immigrant visa|employment-based|lawful permanent|"
                   r"permanent resident|labor certification|\bPERM\b|\bI-485\b|\bI-140\b|"
                   r"green card|immigrant petition"),
}
FEE_PATTERN = r"\bfees?\b"

TOPIC_LABELS = {
    "opt": "OPT", "stem_opt": "STEM OPT", "f1_status": "F-1 status",
    "h1b": "H-1B", "green_card": "Green card", "fees": "Fees",
}

STAGE_TOPICS = {
    "student": {"f1_status", "opt", "stem_opt"},
    "post_opt": {"opt", "stem_opt", "h1b", "f1_status"},
    "stem_opt": {"stem_opt", "opt", "h1b", "green_card", "f1_status"},
    "h1b": {"h1b", "green_card"},
    "green_card": {"green_card"},
}

STATUS_BY_TYPE = {
    "Rule": "final", "Proposed Rule": "proposed",
    "Notice": "notice", "Presidential Document": "order",
}


def tag_topics(title: str, abstract: str) -> list[str]:
    text = f"{title}\n{abstract or ''}"
    topics = [t for t, pat in TOPIC_PATTERNS.items() if re.search(pat, text, re.IGNORECASE)]
    if topics and re.search(FEE_PATTERN, text, re.IGNORECASE):
        topics.append("fees")
    return topics


def affects_stage(topics: list[str], stage: str) -> bool:
    return bool(set(topics) & STAGE_TOPICS.get(stage, set()))


def _parse_date(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _query(term: str, since: date, page: int) -> list[tuple[str, str]]:
    params = [
        ("conditions[term]", term),
        ("conditions[publication_date][gte]", since.isoformat()),
        ("order", "newest"),
        ("per_page", "50"),
        ("page", str(page)),
    ]
    params += [("conditions[type][]", t) for t in DOC_TYPES]
    params += [("fields[]", f) for f in FIELDS]
    return params


def fetch_term(client: httpx.Client, base_url: str, term: str, since: date, max_pages: int = 2) -> list[dict]:
    results: list[dict] = []
    for page in range(1, max_pages + 1):
        resp = client.get(f"{base_url}/documents.json", params=_query(term, since, page))
        resp.raise_for_status()
        data = resp.json()
        results.extend(data.get("results", []))
        if not data.get("next_page_url"):
            break
    return results


def sync_news(db: Session, settings: Settings, today: date | None = None,
              client: httpx.Client | None = None) -> dict:
    """Fetch new documents and store the ones that match a topic."""
    today = today or date.today()
    since = today - timedelta(days=settings.news_lookback_days)
    own_client = client is None
    client = client or httpx.Client(timeout=20, headers={"User-Agent": "deadline-guard/1.0"})
    stats = {"fetched": 0, "new": 0, "updated": 0, "skipped": 0, "errors": 0}
    seen: dict[str, dict] = {}
    try:
        for term in SEARCH_TERMS:
            try:
                for doc in fetch_term(client, settings.fr_base_url, term, since):
                    seen[doc.get("document_number", "")] = doc
            except (httpx.HTTPError, ValueError) as exc:
                stats["errors"] += 1
                log.warning("News fetch failed for %s: %s", term, exc)
    finally:
        if own_client:
            client.close()

    for number, doc in seen.items():
        stats["fetched"] += 1
        title = (doc.get("title") or "").strip()
        pub = _parse_date(doc.get("publication_date"))
        if not number or not title or not pub or not doc.get("html_url"):
            stats["skipped"] += 1
            continue
        abstract = (doc.get("abstract") or "").strip()
        topics = tag_topics(title, abstract)
        if not topics:
            stats["skipped"] += 1
            continue
        agencies = "; ".join(a.get("name") or a.get("raw_name", "") for a in doc.get("agencies") or [])
        row = db.scalar(select(NewsItem).where(NewsItem.document_number == number))
        is_new = row is None
        if is_new:
            row = NewsItem(document_number=number)
            db.add(row)
        row.title = title
        row.abstract = abstract
        row.doc_type = doc.get("type") or ""
        row.agencies = agencies
        row.publication_date = pub
        row.html_url = doc["html_url"]
        row.pdf_url = doc.get("pdf_url") or ""
        row.comments_close_on = _parse_date(doc.get("comments_close_on"))
        row.effective_on = _parse_date(doc.get("effective_on"))
        row.topics = ",".join(topics)
        stats["new" if is_new else "updated"] += 1

    set_meta(db, "last_news_sync", datetime.now(timezone.utc).isoformat())
    db.commit()
    return stats


def set_meta(db: Session, key: str, value: str) -> None:
    row = db.get(Meta, key)
    if row is None:
        db.add(Meta(key=key, value=value))
    else:
        row.value = value


def get_meta(db: Session, key: str) -> str | None:
    row = db.get(Meta, key)
    return row.value if row else None


def news_view(item: NewsItem, today: date, stage: str | None) -> dict:
    topics = [t for t in item.topics.split(",") if t]
    close = item.comments_close_on
    days_to_close = (close - today).days if close else None
    return {
        "document_number": item.document_number,
        "title": item.title,
        "abstract": item.abstract,
        "type": item.doc_type,
        "status": STATUS_BY_TYPE.get(item.doc_type, "notice"),
        "agencies": item.agencies,
        "publication_date": item.publication_date.isoformat(),
        "html_url": item.html_url,
        "pdf_url": item.pdf_url,
        "comments_close_on": close.isoformat() if close else None,
        "comment_open": close is not None and close >= today,
        "days_to_comment_close": days_to_close if days_to_close is not None and days_to_close >= 0 else None,
        "effective_on": item.effective_on.isoformat() if item.effective_on else None,
        "topics": topics,
        "topic_labels": [TOPIC_LABELS.get(t, t) for t in topics],
        "affects_you": bool(stage) and affects_stage(topics, stage),
    }
