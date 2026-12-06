import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, Query

from ..deps import current_user
from ..models import User
from ..rules.deadlines import RULES_AS_OF, build_deadlines, stem_end_for, urgency
from ..rules.profile import profile_dates
from ..rules.unemployment import Job, count_unemployment

router = APIRouter(prefix="/api/v1", tags=["timeline"])
CONTENT = Path(__file__).resolve().parent.parent / "content"


def _watchlist() -> list[dict]:
    return json.loads((CONTENT / "watchlist.json").read_text())["items"]


@router.get("/timeline")
def timeline(
    user: User = Depends(current_user),
    as_of: date | None = Query(default=None, description="Pretend today is this date"),
    include_done: bool = False,
):
    today = as_of or date.today()
    p = user.profile
    rows = []
    for d in build_deadlines(profile_dates(p), today):
        left = (d.due - today).days
        rows.append({**asdict(d), "due": d.due.isoformat(), "days_left": left,
                     "urgency": urgency(left), "mine": False})
    for c in user.deadlines:
        if c.done and not include_done:
            continue
        left = (c.due_date - today).days
        rows.append({"key": f"custom-{c.id}", "id": c.id, "title": c.title, "due": c.due_date.isoformat(),
                     "category": "mine", "kind": "deadline", "detail": c.notes, "basis": "Added by you.",
                     "link": "", "approximate": False, "days_left": left, "urgency": urgency(left),
                     "mine": True, "done": c.done})
    rows.sort(key=lambda r: (r["due"], r["key"]))

    unemployment = None
    if p.stage in ("post_opt", "stem_opt"):
        jobs = [Job(e.start_date, e.end_date, e.hours_per_week) for e in user.employment]
        s = count_unemployment(jobs, today, p.opt_start_date, p.opt_end_date,
                               p.stem_start_date, stem_end_for(profile_dates(p)))
        if s:
            unemployment = {**asdict(s), "starts": s.starts.isoformat(),
                            "limit_reached_on": s.limit_reached_on.isoformat() if s.limit_reached_on else None}

    upcoming = [r for r in rows if r["days_left"] >= 0 and r["kind"] in ("deadline", "opens")]
    return {
        "today": today.isoformat(),
        "rules_as_of": RULES_AS_OF.isoformat(),
        "stage": p.stage,
        "deadlines": rows,
        "next": upcoming[0] if upcoming else None,
        "unemployment": unemployment,
        "heads_up": _watchlist(),
        "disclaimer": ("This is a date calculator, not legal advice. Rules change. "
                       "Check dates with your school's international office (DSO) or an immigration lawyer."),
    }
