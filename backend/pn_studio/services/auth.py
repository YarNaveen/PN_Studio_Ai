"""Accounts: password hashing (scrypt, Python standard library) and login tokens (JWT).

Passwords are never stored or logged — only a salted scrypt hash.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import timedelta

import jwt
from sqlmodel import Session, col, select

from pn_studio.core.config import Settings
from pn_studio.core.errors import ConflictError, ValidationError
from pn_studio.core.secrets import app_secret
from pn_studio.db.models import User, utcnow

SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,}$")


class AuthError(Exception):
    """Wrong email/password or a bad/expired token (always the same vague message)."""


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    try:
        algo, n, r, p, salt, digest = (stored or "").split("$")
        if algo != "scrypt":
            return False
        test = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p)
        )
        return hmac.compare_digest(test.hex(), digest)
    except ValueError:
        return False


def normalize_email(email: str) -> str:
    email = email.strip().lower()
    if not EMAIL_RE.match(email):
        raise ValidationError("Please enter a valid email address.")
    return email


def register(session: Session, settings: Settings, email: str, password: str, name: str) -> User:
    email = normalize_email(email)
    min_len = int(settings.raw["auth"]["min_password_length"])
    if len(password) < min_len:
        raise ValidationError(f"Password must be at least {min_len} characters.")
    if session.exec(select(User).where(col(User.email) == email)).first():
        raise ConflictError("An account with this email already exists. Please log in.")
    user = User(
        email=email, name=" ".join(name.split())[:80], password_hash=hash_password(password)
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def login(session: Session, email: str, password: str) -> User:
    try:
        email = normalize_email(email)
    except ValidationError:
        raise AuthError() from None
    user = session.exec(select(User).where(col(User.email) == email)).first()
    if user is None:
        hash_password(password)  # same work either way: don't reveal which emails exist
        raise AuthError()
    if not verify_password(password, user.password_hash):
        raise AuthError()
    return user


def make_token(settings: Settings, user: User) -> str:
    days = int(settings.raw["auth"]["token_days"])
    payload = {"sub": user.id, "exp": utcnow() + timedelta(days=days), "iat": utcnow()}
    key = app_secret(settings, "jwt_secret", settings.secrets.pn_jwt_secret)
    return jwt.encode(payload, key, algorithm="HS256")


def user_from_token(session: Session, settings: Settings, token: str) -> User:
    key = app_secret(settings, "jwt_secret", settings.secrets.pn_jwt_secret)
    try:
        data = jwt.decode(token, key, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise AuthError() from None
    user = session.get(User, str(data.get("sub", "")))
    if user is None:
        raise AuthError()
    return user
