"""Security primitives: password hashing and JWT signing/verification."""

from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from pwdlib import PasswordHash

from app.core.config import settings

_password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Return a salted, secure hash of the given plain-text password."""
    return _password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return True when the plain password matches the stored hash."""
    if not hashed_password:
        return False
    return _password_hash.verify(plain_password, hashed_password)


def create_access_token(
    subject: str | int,
    role: str,
    department_id: int | None,
    expires_minutes: int | None = None,
) -> str:
    """Create a signed JWT access token with the user's role claims.

    Role is embedded in the token so downstream services can scope behaviour,
    but the *authoritative* role always comes from the database user loaded by
    ``get_current_user``.
    """
    expire_minutes = expires_minutes or settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(subject),
        "role": role,
        "department_id": department_id,
        "iat": now,
        "exp": now + timedelta(minutes=expire_minutes),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and verify a JWT, raising ``JWTError`` on any tampering/expiry."""
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )