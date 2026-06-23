"""
Password hashing using bcrypt.

Uses SHA-256 pre-hashing before bcrypt so passwords longer than 72 bytes
are handled safely (the bcrypt_sha256 pattern — same approach as Django).
"""
import hashlib
import base64
import bcrypt


def _prepare(password: str) -> bytes:
    """SHA-256 digest → base64 → bytes, always ≤44 bytes so bcrypt never truncates."""
    digest = hashlib.sha256(password.encode("utf-8")).digest()
    return base64.b64encode(digest)


def hash_password(password: str) -> str:
    """Hash a plaintext password. Returns a bcrypt hash string."""
    prepared = _prepare(password)
    hashed = bcrypt.hashpw(prepared, bcrypt.gensalt(rounds=12))
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        prepared = _prepare(plain_password)
        return bcrypt.checkpw(prepared, hashed_password.encode("utf-8"))
    except Exception:
        return False
