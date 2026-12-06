from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from ..deps import current_user, get_db
from ..models import User
from ..reminders import parse_days
from ..schemas import ProfileIn

router = APIRouter(prefix="/api/v1", tags=["me"])

DATE_FIELDS = ["program_end_date", "opt_recommendation_date", "opt_start_date", "opt_end_date",
               "stem_start_date", "stem_end_date", "status_end_date", "passport_expiry"]


def profile_out(user: User) -> dict:
    p = user.profile
    out = {"stage": p.stage, "is_stem": p.is_stem, "email_reminders": p.email_reminders,
           "reminder_days": parse_days(p.reminder_days)}
    for f in DATE_FIELDS:
        v = getattr(p, f)
        out[f] = v.isoformat() if v else None
    return out


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email, "created_at": user.created_at.isoformat(),
            "profile": profile_out(user)}


@router.put("/profile")
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = user.profile
    p.stage, p.is_stem, p.email_reminders = body.stage, body.is_stem, body.email_reminders
    p.reminder_days = ",".join(str(n) for n in body.reminder_days)
    for f in DATE_FIELDS:
        setattr(p, f, getattr(body, f))
    db.commit()
    return profile_out(user)


@router.get("/me/export")
def export_my_data(user: User = Depends(current_user)):
    """Everything we store about you, as JSON."""
    return {
        "email": user.email,
        "created_at": user.created_at.isoformat(),
        "profile": profile_out(user),
        "employment": [{"employer": e.employer, "start_date": e.start_date.isoformat(),
                        "end_date": e.end_date.isoformat() if e.end_date else None,
                        "hours_per_week": e.hours_per_week} for e in user.employment],
        "deadlines": [{"title": d.title, "due_date": d.due_date.isoformat(),
                       "notes": d.notes, "done": d.done} for d in user.deadlines],
        "notifications": [{"title": n.title, "created_at": n.created_at.isoformat()} for n in user.notifications],
    }


@router.delete("/me", status_code=204)
def delete_account(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Deletes your account and all your data."""
    db.delete(user)
    db.commit()
    return Response(status_code=204)
