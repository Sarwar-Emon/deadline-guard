from datetime import date

from app.rules.dates import add_months
from app.rules.deadlines import ProfileDates, build_deadlines, next_march_first, stem_end_for, urgency


def by_key(items):
    return {d.key: d for d in items}


def test_add_months_handles_short_months():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert add_months(date(2026, 11, 15), 3) == date(2027, 2, 15)
    assert add_months(date(2026, 11, 15), 24) == date(2028, 11, 15)


def test_student_opt_window():
    p = ProfileDates(stage="student", program_end_date=date(2026, 12, 15))
    d = by_key(build_deadlines(p, date(2026, 11, 26)))
    assert d["opt-window-opens"].due == date(2026, 9, 16)      # 90 days before
    assert d["opt-last-day"].due == date(2027, 2, 13)          # 60 days after
    assert d["program-end"].due == date(2026, 12, 15)
    assert "opt-file-30" not in d


def test_30_day_rule_after_dso_recommendation():
    p = ProfileDates(stage="student", program_end_date=date(2026, 12, 15),
                     opt_recommendation_date=date(2027, 1, 10))
    d = by_key(build_deadlines(p, date(2027, 1, 11)))
    assert d["opt-file-30"].due == date(2027, 2, 9)
    assert "earlier" in d["opt-last-day"].detail   # the 30-day deadline is sooner than the 60-day one


def test_recommendation_after_60_day_limit_does_not_change_last_day():
    p = ProfileDates(stage="student", program_end_date=date(2026, 12, 15),
                     opt_recommendation_date=date(2026, 11, 1))
    d = by_key(build_deadlines(p, date(2026, 11, 2)))
    assert d["opt-file-30"].due == date(2026, 12, 1)
    assert d["opt-last-day"].due == date(2027, 2, 13)


def test_post_opt_with_stem_degree():
    p = ProfileDates(stage="post_opt", is_stem=True, opt_end_date=date(2027, 6, 30))
    d = by_key(build_deadlines(p, date(2027, 1, 1)))
    assert d["stem-window-opens"].due == date(2027, 4, 1)
    assert d["stem-last-day"].due == date(2027, 6, 30)
    assert d["opt-grace-ends"].due == date(2027, 8, 29)


def test_post_opt_without_stem_has_no_stem_items():
    p = ProfileDates(stage="post_opt", is_stem=False, opt_end_date=date(2027, 6, 30))
    keys = by_key(build_deadlines(p, date(2027, 1, 1)))
    assert not any(k.startswith("stem") for k in keys)
    assert "opt-ends" in keys


def test_stem_opt_checkins_and_default_end():
    p = ProfileDates(stage="stem_opt", stem_start_date=date(2027, 7, 1))
    assert stem_end_for(p) == date(2029, 6, 30)
    d = by_key(build_deadlines(p, date(2027, 7, 2)))
    assert d["stem-report-6"].due == date(2028, 1, 1)
    assert d["stem-report-12"].due == date(2028, 7, 1)
    assert "I-983" in d["stem-report-12"].title
    assert d["stem-report-24"].due == date(2029, 7, 1)
    assert d["stem-ends"].due == date(2029, 6, 30)
    assert d["stem-grace-ends"].due == date(2029, 8, 29)


def test_stem_opt_uses_given_end_date():
    p = ProfileDates(stage="stem_opt", stem_start_date=date(2027, 7, 1), stem_end_date=date(2029, 5, 1))
    assert stem_end_for(p) == date(2029, 5, 1)


def test_stage_hides_unrelated_deadlines():
    p = ProfileDates(stage="h1b", program_end_date=date(2026, 12, 15), opt_end_date=date(2027, 6, 30),
                     status_end_date=date(2029, 9, 30))
    keys = by_key(build_deadlines(p, date(2026, 11, 26)))
    assert list(keys) == ["status-ends"]


def test_h1b_heads_up_and_next_march():
    assert next_march_first(date(2026, 11, 26)) == date(2027, 3, 1)
    assert next_march_first(date(2027, 3, 1)) == date(2027, 3, 1)
    assert next_march_first(date(2027, 3, 2)) == date(2028, 3, 1)
    d = by_key(build_deadlines(ProfileDates(stage="student"), date(2026, 11, 26)))
    assert d["h1b-season"].approximate is True
    assert "h1b-season" not in by_key(build_deadlines(ProfileDates(stage="green_card"), date(2026, 11, 26)))


def test_passport():
    p = ProfileDates(stage="green_card", passport_expiry=date(2027, 12, 31))
    d = by_key(build_deadlines(p, date(2026, 11, 26)))
    assert d["passport-expires"].due == date(2027, 12, 31)
    assert d["passport-renew"].due == date(2027, 7, 4)   # 180 days before


def test_results_are_sorted_by_date():
    p = ProfileDates(stage="student", program_end_date=date(2026, 12, 15), passport_expiry=date(2027, 1, 1))
    dues = [d.due for d in build_deadlines(p, date(2026, 11, 26))]
    assert dues == sorted(dues)


def test_every_deadline_has_a_basis():
    p = ProfileDates(stage="stem_opt", stem_start_date=date(2027, 7, 1), passport_expiry=date(2030, 1, 1))
    for d in build_deadlines(p, date(2027, 7, 2)):
        assert d.basis and d.detail and d.title


def test_urgency_levels():
    assert urgency(-1) == "past"
    assert urgency(0) == "urgent" and urgency(7) == "urgent"
    assert urgency(8) == "soon" and urgency(30) == "soon"
    assert urgency(31) == "later"
