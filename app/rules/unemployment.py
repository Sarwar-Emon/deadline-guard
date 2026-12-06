"""Counts unemployment days on OPT.

Rule (ICE Study in the States, USCIS): up to 90 days of unemployment during
post-completion OPT. With an approved 24-month STEM extension the total for all
OPT is 150 days. Working at least 20 hours a week counts as employed.
This is a calculator based on the dates you enter. Your school (DSO) is the
final source for your SEVIS record.
"""
from dataclasses import dataclass
from datetime import date

from .dates import days

MIN_HOURS = 20
LIMIT_OPT = 90
LIMIT_STEM = 150


@dataclass
class Job:
    start: date
    end: date | None  # None = still working
    hours: int = 40


@dataclass
class UnemploymentSummary:
    used: int
    limit: int
    left: int
    unemployed_today: bool
    limit_reached_on: date | None  # if you stay without a qualifying job from today
    status: str                    # ok | watch | danger | over
    starts: date
    note: str


def _spans(opt_start, opt_end, stem_start, stem_end):
    spans = []
    if opt_start and opt_end:
        spans.append((opt_start, opt_end))
    if stem_start and stem_end:
        spans.append((stem_start, stem_end))
    return spans


def count_unemployment(
    jobs: list[Job],
    today: date,
    opt_start: date | None,
    opt_end: date | None,
    stem_start: date | None = None,
    stem_end: date | None = None,
) -> UnemploymentSummary | None:
    spans = _spans(opt_start, opt_end, stem_start, stem_end)
    if not spans:
        return None

    employed: set[date] = set()
    for j in jobs:
        if j.hours < MIN_HOURS:
            continue
        last = min(j.end or today, today)
        d = j.start
        while d <= last:
            employed.add(d)
            d += days(1)

    used = 0
    for s, e in spans:
        d = s
        last = min(e, today)
        while d <= last:
            if d not in employed:
                used += 1
            d += days(1)

    limit = LIMIT_STEM if stem_start else LIMIT_OPT
    left = max(limit - used, 0)
    in_span = any(s <= today <= e for s, e in spans)
    unemployed_today = in_span and today not in employed

    reached = None
    if unemployed_today and left > 0:
        reached = today + days(left)
    elif left == 0 and used >= limit:
        reached = None

    if used > limit:
        status = "over"
    elif used >= limit * 0.8:
        status = "danger"
    elif used >= limit * 0.5:
        status = "watch"
    else:
        status = "ok"

    note = (f"Counted from your OPT start date. A job counts when it is at least {MIN_HOURS} hours a week. "
            "Time outside the US counts as unemployed unless you work for a US employer. "
            "Check your number with your school (DSO).")
    return UnemploymentSummary(
        used=used, limit=limit, left=left, unemployed_today=unemployed_today,
        limit_reached_on=reached, status=status, starts=spans[0][0], note=note)
