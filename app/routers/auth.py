from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..deps import client_ip, get_db, get_settings
from ..models import Profile, User
from ..schemas import Credentials, TokenOut
from ..security import DUMMY_HASH, create_token, hash_password, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _throttle(request: Request) -> None:
    if not request.app.state.auth_limiter.allow(client_ip(request)):
        raise HTTPException(429, "Too many tries. Please wait a minute.")


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: Credentials, request: Request, db: Session = Depends(get_db),
             settings: Settings = Depends(get_settings)):
    _throttle(request)
    email = body.email.strip().lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "That email is already registered. Try logging in.")
    user = User(email=email, password_hash=hash_password(body.password))
    user.profile = Profile()
    db.add(user)
    db.commit()
    return TokenOut(access_token=create_token(user.id, settings.secret_key, settings.token_minutes))


@router.post("/login", response_model=TokenOut)
def login(body: Credentials, request: Request, db: Session = Depends(get_db),
          settings: Settings = Depends(get_settings)):
    _throttle(request)
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if not user or not ok:
        raise HTTPException(401, "Email or password is wrong.")
    return TokenOut(access_token=create_token(user.id, settings.secret_key, settings.token_minutes))
