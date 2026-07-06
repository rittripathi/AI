"""Auth building blocks: password hashing + JWT tokens.

Passwords use PBKDF2-HMAC-SHA256 from the standard library — a per-user
random salt and 200k iterations, stored as "salt$hash" hex. (bcrypt/argon2
are the production-grade choices; PBKDF2 keeps this dependency-free and is
a perfectly respectable interview answer.)

Tokens are standard JWTs (PyJWT): payload {"sub": user_id, "exp": ...},
signed with a server-side secret. Stateless — the server stores nothing per
login, which is exactly the trade-off (can't revoke a single token early)
you should be able to discuss.

No FastAPI imports here; the route layer wires this in via a dependency.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from . import config

PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ITERATIONS)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected_hex = stored.split("$", 1)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ITERATIONS)
    # compare_digest prevents timing attacks (comparing byte-by-byte with ==
    # leaks how many leading bytes matched).
    return secrets.compare_digest(digest.hex(), expected_hex)


def create_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(hours=config.TOKEN_TTL_HOURS),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def verify_token(token: str) -> int | None:
    """Return the user id, or None if the token is invalid/expired."""
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[config.JWT_ALGORITHM])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
