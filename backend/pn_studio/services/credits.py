"""Credit wallet. The ledger is the truth: balance = sum of all changes for a user.

Flow for a film with AI motion:
  choose → reserve (-cost) → film done → spend (0, marks it used)
                           → failed / cancelled / no AI motion possible → release (+cost)
Purchases are MOCK only (no real money) until a payment provider is added.
"""

from __future__ import annotations

from sqlmodel import Session, col, func, select

from pn_studio.core.config import Settings
from pn_studio.core.errors import ConflictError, ValidationError
from pn_studio.db.models import CreditLedger, Job


def balance(session: Session, user_id: str) -> int:
    stmt = select(func.coalesce(func.sum(CreditLedger.change), 0)).where(
        CreditLedger.user_id == user_id
    )
    return int(session.exec(stmt).one())


def _add(session: Session, user_id: str, change: int, reason: str, job_id: str | None) -> None:
    session.add(CreditLedger(user_id=user_id, change=change, reason=reason, job_id=job_id))


def grant_signup_bonus(session: Session, settings: Settings, user_id: str) -> None:
    bonus = int(settings.raw["credits"]["signup_bonus"])
    if bonus:
        _add(session, user_id, bonus, "bonus", None)
        session.commit()


def mock_purchase(session: Session, settings: Settings, user_id: str, pack: str) -> int:
    c = settings.raw["credits"]
    if settings.secrets.pn_env == "prod" or not c.get("mock_purchases"):
        raise ConflictError("Buying credits isn't available yet.")
    packs = c["packs"]
    if pack not in packs:
        raise ValidationError("Unknown credit pack.")
    _add(session, user_id, int(packs[pack]["credits"]), "purchase", None)
    session.commit()
    return balance(session, user_id)


def reserve(session: Session, settings: Settings, job: Job, cost: int | None = None) -> int:
    """Hold the AI cost for this job (default: one final film). Raises if too low."""
    cost = int(settings.raw["credits"]["final_ai_cost"]) if cost is None else cost
    if balance(session, job.user_id) < cost:
        raise ConflictError(
            f"You need {cost} credits for AI motion. Choose the free version or buy credits."
        )
    _add(session, job.user_id, -cost, "reserve", job.id)
    job.credits_reserved = cost
    return cost


def settle(session: Session, job: Job, used: bool) -> None:
    """After the final: keep the credits (spend) or give them back (release)."""
    held = job.credits_reserved or 0
    if held <= 0:
        return
    if used:
        _add(session, job.user_id, 0, "spend", job.id)
    else:
        _add(session, job.user_id, held, "release", job.id)
    job.credits_reserved = 0


def totals(session: Session) -> dict[str, int]:
    rows = session.exec(
        select(CreditLedger.reason, func.sum(CreditLedger.change)).group_by(CreditLedger.reason)
    ).all()
    return {str(r): int(v or 0) for r, v in rows}


def jobs_today(session: Session, user_id: str) -> int:
    from datetime import timedelta

    from pn_studio.db.models import utcnow

    since = utcnow() - timedelta(hours=24)
    stmt = (
        select(func.count())
        .select_from(Job)
        .where(Job.user_id == user_id, col(Job.created_at) >= since)
    )
    return int(session.exec(stmt).one())
