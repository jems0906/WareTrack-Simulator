import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Optional

PBKDF2_PREFIX = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 120_000


def hash_password(password: str, salt: Optional[str] = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"{PBKDF2_PREFIX}${PBKDF2_ITERATIONS}${salt}${derived_key}"


def is_hashed_password(value: str) -> bool:
    return isinstance(value, str) and value.startswith(f"{PBKDF2_PREFIX}$")


def verify_password(password: str, stored_value: str) -> bool:
    if not stored_value:
        return False

    if is_hashed_password(stored_value):
        parts = stored_value.split("$", 3)
        if len(parts) != 4:
            return False

        _, iterations_raw, salt, expected = parts
        try:
            iterations = int(iterations_raw)
        except ValueError:
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        ).hex()
        return hmac.compare_digest(actual, expected)

    # Backward compatibility: existing plaintext records are still accepted
    # until automatic reseeding upgrades them to hashed values.
    return hmac.compare_digest(password, stored_value)


def token_expired(expires_at: datetime) -> bool:
    return datetime.utcnow() >= expires_at


def token_expiry(ttl_seconds: int) -> datetime:
    return datetime.utcnow() + timedelta(seconds=ttl_seconds)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
