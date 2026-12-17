"""Accounts + credits: register, log in, me, credit packs, mock purchase."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from pn_studio.api.deps import get_app_settings, get_current_user, get_session, require_api_key
from pn_studio.core.config import Settings
from pn_studio.core.logging import get_logger
from pn_studio.db.models import User
from pn_studio.services import auth, credits

router = APIRouter(tags=["account"], dependencies=[Depends(require_api_key)])
log = get_logger(__name__)
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
UserDep = Annotated[User | None, Depends(get_current_user)]


class RegisterIn(BaseModel):
    email: str
    password: str
    name: str = ""


class LoginIn(BaseModel):
    email: str
    password: str


class MeOut(BaseModel):
    id: str
    email: str | None
    name: str
    is_admin: bool
    logged_in: bool
    credits: int
    films_today: int
    films_per_day: int
    ai_film_cost: int


class TokenOut(BaseModel):
    token: str
    me: MeOut


class PackOut(BaseModel):
    id: str
    credits: int
    price_inr: int


class PacksOut(BaseModel):
    packs: list[PackOut]
    mock: bool  # True = no real payment happens


class BuyIn(BaseModel):
    pack: str


def me_out(session: Session, settings: Settings, user: User | None) -> MeOut:
    c = settings.raw["credits"]
    uid = user.id if user else "local"
    return MeOut(
        id=uid,
        email=user.email if user else None,
        name=user.name if user else "Local tester",
        is_admin=bool(user.is_admin) if user else True,
        logged_in=user is not None,
        credits=credits.balance(session, uid),
        films_today=credits.jobs_today(session, uid),
        films_per_day=int(c["free_jobs_per_day"]),
        ai_film_cost=int(c["final_ai_cost"]),
    )


@router.post("/auth/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, session: SessionDep, settings: SettingsDep) -> TokenOut:
    user = auth.register(session, settings, body.email, body.password, body.name)
    credits.grant_signup_bonus(session, settings, user.id)
    log.info("new account %s", user.id)  # never log the email or password
    return TokenOut(token=auth.make_token(settings, user), me=me_out(session, settings, user))


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, session: SessionDep, settings: SettingsDep) -> TokenOut:
    try:
        user = auth.login(session, body.email, body.password)
    except auth.AuthError:
        raise HTTPException(401, "Email or password is not right.") from None
    return TokenOut(token=auth.make_token(settings, user), me=me_out(session, settings, user))


@router.get("/auth/me", response_model=MeOut)
def me(session: SessionDep, settings: SettingsDep, user: UserDep) -> MeOut:
    return me_out(session, settings, user)


@router.get("/credits/packs", response_model=PacksOut)
def packs(settings: SettingsDep) -> PacksOut:
    c = settings.raw["credits"]
    return PacksOut(
        packs=[
            PackOut(id=k, credits=int(v["credits"]), price_inr=int(v["price_inr"]))
            for k, v in c["packs"].items()
        ],
        mock=bool(c.get("mock_purchases")) and settings.secrets.pn_env != "prod",
    )


@router.post("/credits/buy", response_model=MeOut)
def buy(body: BuyIn, session: SessionDep, settings: SettingsDep, user: UserDep) -> MeOut:
    """MOCK purchase: adds credits without any payment (dev/testing only)."""
    if user is None:
        raise HTTPException(401, "Please log in to buy credits.")
    credits.mock_purchase(session, settings, user.id, body.pack)
    return me_out(session, settings, user)
