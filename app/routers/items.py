"""Your jobs (for the unemployment counter) and your own deadlines."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..deps import current_user, get_db
from ..models import CustomDeadline, EmploymentPeriod, User
from ..schemas import DeadlineIn, DeadlineOut, EmploymentIn, EmploymentOut

router = APIRouter(prefix="/api/v1", tags=["items"])
MAX_ROWS = 200


def _owned(db: Session, model, item_id: int, user: User):
    row = db.get(model, item_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, "Not found.")
    return row


@router.get("/employment", response_model=list[EmploymentOut])
def list_employment(user: User = Depends(current_user)):
    return [EmploymentOut.model_validate(e, from_attributes=True) for e in user.employment]


@router.post("/employment", response_model=EmploymentOut, status_code=201)
def add_employment(body: EmploymentIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if len(user.employment) >= MAX_ROWS:
        raise HTTPException(409, "Too many entries.")
    row = EmploymentPeriod(user_id=user.id, **body.model_dump())
    db.add(row)
    db.commit()
    return EmploymentOut.model_validate(row, from_attributes=True)


@router.put("/employment/{item_id}", response_model=EmploymentOut)
def update_employment(item_id: int, body: EmploymentIn, user: User = Depends(current_user),
                      db: Session = Depends(get_db)):
    row = _owned(db, EmploymentPeriod, item_id, user)
    for k, v in body.model_dump().items():
        setattr(row, k, v)
    db.commit()
    return EmploymentOut.model_validate(row, from_attributes=True)


@router.delete("/employment/{item_id}", status_code=204)
def delete_employment(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, EmploymentPeriod, item_id, user))
    db.commit()
    return Response(status_code=204)


@router.get("/deadlines", response_model=list[DeadlineOut])
def list_deadlines(user: User = Depends(current_user)):
    return [DeadlineOut.model_validate(d, from_attributes=True) for d in user.deadlines]


@router.post("/deadlines", response_model=DeadlineOut, status_code=201)
def add_deadline(body: DeadlineIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if len(user.deadlines) >= MAX_ROWS:
        raise HTTPException(409, "Too many entries.")
    row = CustomDeadline(user_id=user.id, **body.model_dump())
    db.add(row)
    db.commit()
    return DeadlineOut.model_validate(row, from_attributes=True)


@router.put("/deadlines/{item_id}", response_model=DeadlineOut)
def update_deadline(item_id: int, body: DeadlineIn, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    row = _owned(db, CustomDeadline, item_id, user)
    for k, v in body.model_dump().items():
        setattr(row, k, v)
    db.commit()
    return DeadlineOut.model_validate(row, from_attributes=True)


@router.delete("/deadlines/{item_id}", status_code=204)
def delete_deadline(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, CustomDeadline, item_id, user))
    db.commit()
    return Response(status_code=204)
