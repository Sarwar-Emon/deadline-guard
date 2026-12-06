from .deadlines import ProfileDates


def profile_dates(p) -> ProfileDates:
    """Copy the date fields of a Profile row into the plain object the rules use."""
    return ProfileDates(
        stage=p.stage, is_stem=bool(p.is_stem),
        program_end_date=p.program_end_date, opt_recommendation_date=p.opt_recommendation_date,
        opt_start_date=p.opt_start_date, opt_end_date=p.opt_end_date,
        stem_start_date=p.stem_start_date, stem_end_date=p.stem_end_date,
        status_end_date=p.status_end_date, passport_expiry=p.passport_expiry,
    )
