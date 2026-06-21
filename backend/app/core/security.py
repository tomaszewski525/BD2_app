from datetime import datetime, timedelta, timezone
from typing import Any, Union
import hashlib
import jwt
from app.core.config import settings


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies a plain-text password against its SHA-256 hash.
    For production, we recommend replacing this with passlib.hash.bcrypt or Argon2.
    For this database-delegated skeleton, a robust base hash is used.
    """
    algorithm, salt, hash_val = hashed_password.split("$")
    if algorithm != "sha256":
        return False
    calculated_hash = hashlib.sha256((salt + plain_password).encode("utf-8")).hexdigest()
    return calculated_hash == hash_val


def get_password_hash(password: str) -> str:
    """
    Generates a secure SHA-256 salted hash of a password.
    """
    import uuid
    salt = uuid.uuid4().hex
    hash_val = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return f"sha256${salt}${hash_val}"


def create_access_token(subject: Union[str, Any], role: str, expires_delta: timedelta = None) -> str:
    """
    Creates a signed JWT access token containing user identity and their assigned role.
    """
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "role": role,
    }
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt
