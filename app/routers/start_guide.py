import json
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException

from ..rules.deadlines import RULES_AS_OF
from ..rules.start_guide import build_start_plan

router = APIRouter(prefix="/api/v1", tags=["start-guide"])
CONTENT = Path(__file__).resolve().parent.parent / "content"


@router.get("/start-guide")
def start_guide(path: Literal["bachelor", "master"] = "bachelor", term_start: date | None = None,
                as_of: date | None = None):
    """Steps for a student who is not in the US yet. Public: no login, nothing is stored.
    With term_start, every step gets suggested start-by and finish-by dates."""
    data = json.loads((CONTENT / "start.json").read_text())
    today = as_of or date.today()
    if term_start is not None and term_start <= today:
        raise HTTPException(422, "Pick a start date that is in the future.")
    if term_start is not None and (term_start - today).days > 365 * 4:
        raise HTTPException(422, "Pick a start date within the next 4 years.")
    return {
        **{k: v for k, v in data.items() if k != "steps"},
        "path": path,
        "term_start": term_start,
        "as_of": today,
        "rules_as_of": RULES_AS_OF.isoformat(),
        "steps": build_start_plan(data["steps"], path, term_start, today),
    }
