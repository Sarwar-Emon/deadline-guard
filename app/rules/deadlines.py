"""Turns a person's dates into a list of deadlines.

The rules here come from official sources (USCIS, ICE Study in the States) and
school guides, checked on RULES_AS_OF. Rules change, so every deadline carries a
short `basis` sentence and a link, and the app shows RULES_AS_OF everywhere.
This is a date calculator, not legal advice.
"""
from dataclasses import dataclass
from datetime import date

from .dates import add_months, days

RULES_AS_OF = date(2026, 11, 26)

OPT_LINK = "https://studyinthestates.dhs.gov/sevis-help-hub/student-records/fm-student-employment/f-1-optional-practical-training-opt"
STEM_LINK = "https://studyinthestates.dhs.gov/stem-opt-hub/stem-opt-extension-overview"
CAPGAP_LINK = "https://studyinthestates.dhs.gov/sevis-help-hub/student-records/fm-status/f-1-cap-gap-extension"

GRACE_DAYS = 60  # grace period after studies or OPT end (a paused 2026 rule would cut it to 30)


@dataclass
class ProfileDates:
    stage: str = "student"
    is_stem: bool = False
    program_end_date: date | None = None
    opt_recommendation_date: date | None = None
    opt_start_date: date | None = None
    opt_end_date: date | None = None
    stem_start_date: date | None = None
    stem_end_date: date | None = None
    status_end_date: date | None = None
    passport_expiry: date | None = None


@dataclass
class Deadline:
    key: str
    title: str
    due: date
    category: str          # opt | stem_opt | h1b | status | travel
    kind: str              # deadline | opens | milestone | heads_up
    detail: str
    basis: str
    link: str = ""
    approximate: bool = False


def urgency(days_left: int) -> str:
    if days_left < 0:
        return "past"
    if days_left <= 7:
        return "urgent"
    if days_left <= 30:
        return "soon"
    return "later"


def next_march_first(today: date) -> date:
    this_year = date(today.year, 3, 1)
    return this_year if this_year >= today else date(today.year + 1, 3, 1)


def stem_end_for(p: ProfileDates) -> date | None:
    if p.stem_end_date:
        return p.stem_end_date
    if p.stem_start_date:
        return add_months(p.stem_start_date, 24) - days(1)
    return None


def build_deadlines(p: ProfileDates, today: date) -> list[Deadline]:
    out: list[Deadline] = []

    # 1. Applying for OPT while still a student
    if p.stage == "student" and p.program_end_date:
        end = p.program_end_date
        opens = end - days(90)
        closes = end + days(GRACE_DAYS)
        out.append(Deadline(
            "opt-window-opens", "OPT application window opens", opens, "opt", "opens",
            "This is the earliest day USCIS accepts your OPT application. Ask your school (the DSO) "
            "for the OPT recommendation on your I-20 first.",
            "USCIS accepts post-completion OPT applications from 90 days before the program end date.",
            OPT_LINK))
        out.append(Deadline(
            "program-end", "Your program ends", end, "status", "milestone",
            "This is the end date on your I-20. It should match your real last day of studies.",
            "The OPT windows are counted from the program end date on the I-20.", OPT_LINK))
        last = closes
        detail = ("USCIS must receive your complete OPT application by this day. "
                  "It is also the end of your 60-day grace period after studies.")
        if p.opt_recommendation_date:
            file_by = p.opt_recommendation_date + days(30)
            out.append(Deadline(
                "opt-file-30", "File Form I-765 (30 days after DSO recommendation)", file_by,
                "opt", "deadline",
                "USCIS must receive your Form I-765 within 30 days after your school enters the "
                "OPT recommendation. If you are late, USCIS denies it and you lose the fee. "
                "Ask your school for a new recommendation.",
                "You must file within 30 days of the DSO recommendation in SEVIS.", OPT_LINK))
            if file_by < last:
                last = file_by
                detail = "This is the earlier of your two OPT filing deadlines."
        out.append(Deadline(
            "opt-last-day", "Last day for USCIS to receive your OPT application", closes,
            "opt", "deadline", detail,
            "Post-completion OPT can be filed up to 60 days after the program end date.", OPT_LINK))

    # 2. On post-completion OPT
    if p.stage == "post_opt" and p.opt_end_date:
        end = p.opt_end_date
        if p.is_stem:
            out.append(Deadline(
                "stem-window-opens", "STEM OPT application window opens", end - days(90),
                "stem_opt", "opens",
                "Ask your school for the STEM OPT recommendation and complete Form I-983 with your "
                "employer. Your employer must use E-Verify.",
                "You may file for the 24-month STEM extension up to 90 days before your OPT ends.",
                STEM_LINK))
            out.append(Deadline(
                "stem-last-day", "Last day for USCIS to receive your STEM OPT application", end,
                "stem_opt", "deadline",
                "USCIS must receive it on or before the day your current OPT ends.",
                "The application must be received before the current OPT expires.", STEM_LINK))
        out.append(Deadline(
            "opt-ends", "Your OPT work permit ends", end, "opt", "milestone",
            "After this date you may not work unless you have a STEM extension, a cap-gap "
            "extension or a new status.",
            "The EAD card shows the end date.", OPT_LINK))
        out.append(Deadline(
            "opt-grace-ends", "End of the 60-day grace period after OPT", end + days(GRACE_DAYS),
            "status", "deadline",
            "By this day you need a new status, a transfer to a new program, or you must leave the US.",
            "F-1 students have a 60-day grace period after OPT ends (a paused 2026 rule would shorten it to 30).",
            OPT_LINK))

    # 3. On the STEM OPT extension
    if p.stage == "stem_opt" and p.stem_start_date:
        start = p.stem_start_date
        end = stem_end_for(p)
        for months, title, extra in (
            (6, "6-month check-in with your school", ""),
            (12, "12-month check-in and I-983 self-evaluation", " Complete the 12-month evaluation on Form I-983."),
            (18, "18-month check-in with your school", ""),
            (24, "24-month check-in and final I-983 evaluation", " Complete the final evaluation on Form I-983."),
        ):
            d = add_months(start, months)
            out.append(Deadline(
                f"stem-report-{months}", title, d, "stem_opt", "deadline",
                "Your school asks you to confirm your name, address and employer about every 6 months. "
                "Reports can be sent up to 30 days before and no later than 10 days after this date." + extra,
                "STEM OPT students report to their DSO every 6 months and file evaluations at 12 and 24 months.",
                STEM_LINK))
        if end:
            out.append(Deadline(
                "stem-ends", "Your STEM OPT ends", end, "stem_opt", "milestone",
                "You need a new status (such as H-1B) before this date, or you have 60 days to leave.",
                "STEM OPT lasts 24 months.", STEM_LINK))
            out.append(Deadline(
                "stem-grace-ends", "End of the 60-day grace period after STEM OPT", end + days(GRACE_DAYS),
                "status", "deadline",
                "By this day you need a new status or a transfer, or you must leave the US.",
                "F-1 students have a 60-day grace period after OPT ends.", STEM_LINK))

    # 4. Other stages: one date the person gives us
    if p.status_end_date and p.stage in ("h1b", "green_card"):
        title = ("Your H-1B (or other work status) ends" if p.stage == "h1b"
                 else "Your current status or work permit ends")
        out.append(Deadline(
            "status-ends", title, p.status_end_date, "status", "deadline",
            "Talk to your employer and an immigration lawyer well before this date. "
            "Extensions take time.",
            "Date you entered from your approval notice (I-797) or work permit.", ""))

    # 5. H-1B season heads-up for people who are still students or on OPT
    if p.stage in ("student", "post_opt", "stem_opt"):
        march = next_march_first(today)
        out.append(Deadline(
            "h1b-season", "H-1B registration season starts (about)", march, "h1b", "heads_up",
            "Your employer registers you in March, not you. Ask early whether your employer "
            "sponsors. USCIS announces the exact dates each year. If your employer files an H-1B "
            "and your OPT ends before April 1, cap-gap can keep you in status until April 1 "
            "or until the H-1B starts.",
            "The H-1B cap registration is held in March. Selection is by wage level since Feb 2026.",
            CAPGAP_LINK, approximate=True))

    # 6. Passport
    if p.passport_expiry:
        out.append(Deadline(
            "passport-renew", "Renew your passport (6 months before it expires)",
            p.passport_expiry - days(180), "travel", "heads_up",
            "Many countries and airlines want 6 months of validity left, and visas need a valid passport.",
            "Common 6-month rule. Check the rule for the country you travel to.", ""))
        out.append(Deadline(
            "passport-expires", "Your passport expires", p.passport_expiry, "travel", "milestone",
            "Renew it early.", "Date printed in your passport.", ""))

    out.sort(key=lambda d: (d.due, d.key))
    return out
