"""Dates for the "Start from zero" guide. Pure functions: no database, no clock."""
from datetime import date, timedelta

from .dates import add_months


def step_status(start_by: date, finish_by: date, today: date) -> str:
    """'done_window' = the suggested window is over, 'now' = inside it, 'later' = not yet."""
    if today > finish_by:
        return "past"
    if today >= start_by:
        return "now"
    return "later"


def build_start_plan(steps: list[dict], path: str, term_start: date | None, today: date) -> list[dict]:
    """Return the steps for one path. With a term start date, each step also gets
    start_by / finish_by dates, a status and the days left, counted back from the term start."""
    out = []
    for s in steps:
        item = {k: v for k, v in s.items() if k not in ("path_notes", "start_months_before", "finish_months_before")}
        item["path_notes"] = s.get("path_notes", {}).get(path, [])
        item["start_months_before"] = s["start_months_before"]
        item["finish_months_before"] = s["finish_months_before"]
        item["start_by"] = item["finish_by"] = item["status"] = item["days_to_finish"] = item["key_date"] = None
        if term_start is not None:
            start_by = add_months(term_start, -s["start_months_before"])
            finish_by = add_months(term_start, -s["finish_months_before"])
            item["start_by"] = start_by
            item["finish_by"] = finish_by
            item["status"] = step_status(start_by, finish_by, today)
            item["days_to_finish"] = (finish_by - today).days
            kd = s.get("key_date")
            if kd:
                item["key_date"] = {"label": kd["label"], "date": term_start - timedelta(days=kd["days_before_start"])}
        out.append(item)
    return out
