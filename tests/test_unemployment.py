from datetime import date

from app.rules.unemployment import Job, count_unemployment

OPT = (date(2026, 6, 1), date(2027, 5, 31))


def test_no_dates_no_counter():
    assert count_unemployment([], date(2026, 8, 1), None, None) is None


def test_gap_before_first_job():
    s = count_unemployment([Job(date(2026, 7, 1), None, 40)], date(2026, 8, 1), *OPT)
    assert s.used == 30            # June 1 to June 30
    assert s.limit == 90 and s.left == 60
    assert s.unemployed_today is False and s.limit_reached_on is None
    assert s.status == "ok"


def test_part_time_under_20_hours_does_not_count():
    s = count_unemployment([Job(date(2026, 6, 1), None, 15)], date(2026, 6, 30), *OPT)
    assert s.used == 30
    s2 = count_unemployment([Job(date(2026, 6, 1), None, 20)], date(2026, 6, 30), *OPT)
    assert s2.used == 0


def test_unemployed_today_projects_limit_date():
    s = count_unemployment([], date(2026, 6, 10), *OPT)
    assert s.used == 10 and s.left == 80
    assert s.unemployed_today is True
    assert s.limit_reached_on == date(2026, 8, 29)   # today + 80 days


def test_job_that_ended_leaves_a_new_gap():
    jobs = [Job(date(2026, 6, 1), date(2026, 8, 31), 40)]
    s = count_unemployment(jobs, date(2026, 10, 1), *OPT)
    assert s.used == 31            # Sep 1 to Oct 1, today counts too
    assert s.unemployed_today is True


def test_future_days_are_not_counted():
    s = count_unemployment([], date(2026, 5, 1), *OPT)   # OPT has not started
    assert s.used == 0 and s.unemployed_today is False


def test_after_opt_ends_nothing_more_is_counted():
    s = count_unemployment([], date(2028, 1, 1), *OPT)
    assert s.used == 365 and s.status == "over"


def test_stem_extension_raises_limit_and_carries_days():
    stem = (date(2027, 6, 1), date(2029, 5, 31))
    jobs = [Job(date(2026, 7, 11), None, 40)]            # 40 unemployed days in the first OPT
    s = count_unemployment(jobs, date(2027, 9, 1), *OPT, *stem)
    assert s.used == 40
    assert s.limit == 150 and s.left == 110


def test_status_levels():
    from datetime import timedelta
    # n unemployed days at the start of OPT, then a full-time job
    for n, expected in ((10, "ok"), (45, "watch"), (72, "danger"), (91, "over")):
        start = date(2026, 6, 1) + timedelta(days=n)
        s = count_unemployment([Job(start, None, 40)], date(2027, 1, 1), *OPT)
        assert s.used == n and s.status == expected, (n, s)
