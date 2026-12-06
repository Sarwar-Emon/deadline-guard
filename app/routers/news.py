from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..deps import current_user, get_db, get_settings, optional_user
from ..models import NewsItem, User
from ..news import TOPIC_LABELS, get_meta, news_view, sync_news

router = APIRouter(prefix="/api/v1/news", tags=["news"])
MIN_MINUTES_BETWEEN_REFRESH = 15


@router.get("")
def list_news(
    topic: str | None = Query(default=None, max_length=20),
    status: str | None = Query(default=None, pattern="^(proposed|final|notice|order)$"),
    mine: bool = False,
    limit: int = Query(default=50, ge=1, le=100),
    user: User | None = Depends(optional_user),
    db: Session = Depends(get_db),
):
    today = date.today()
    stage = user.profile.stage if user else None
    rows = db.scalars(select(NewsItem).order_by(NewsItem.publication_date.desc(), NewsItem.id.desc())).all()
    items = [news_view(r, today, stage) for r in rows]
    if topic:
        items = [i for i in items if topic in i["topics"]]
    if status:
        items = [i for i in items if i["status"] == status]
    if mine and stage:
        items = [i for i in items if i["affects_you"]]
    return {
        "items": items[:limit],
        "total": len(items),
        "topics": TOPIC_LABELS,
        "last_synced": get_meta(db, "last_news_sync"),
        "source": "Federal Register (federalregister.gov), the official daily journal of the US government.",
    }


@router.post("/refresh")
def refresh(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db),
            settings: Settings = Depends(get_settings)):
    last = get_meta(db, "last_news_sync")
    if last:
        minutes = (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds() / 60
        if minutes < MIN_MINUTES_BETWEEN_REFRESH:
            raise HTTPException(429, f"News was updated {int(minutes)} minutes ago. Please try again later.")
    return sync_news(db, settings)
