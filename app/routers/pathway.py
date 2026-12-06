import json
from pathlib import Path

from fastapi import APIRouter

from ..rules.deadlines import RULES_AS_OF

router = APIRouter(prefix="/api/v1", tags=["pathway"])
CONTENT = Path(__file__).resolve().parent.parent / "content"


@router.get("/pathway")
def pathway():
    """The road from student to green card. Same for everyone, so no login needed."""
    data = json.loads((CONTENT / "pathway.json").read_text())
    return {**data, "rules_as_of": RULES_AS_OF.isoformat()}
