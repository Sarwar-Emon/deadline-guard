import json
from pathlib import Path

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1", tags=["routes"])
CONTENT = Path(__file__).resolve().parent.parent / "content"


@router.get("/routes")
def green_card_routes():
    """Green card routes guide + compare table. Same for everyone, so no login needed."""
    return json.loads((CONTENT / "routes.json").read_text())
