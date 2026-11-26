"""Security utilities: PBKDF2 password hashing, HS256 JWT tokens, and AES-256-GCM API key encryption."""

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, Optional

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from src.config import Settings, get_settings


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2-SHA256 hash."""
    try:
        scheme, salt_b64, digest_b64 = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
        return hmac.compare_digest(candidate, expected)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(
    subject: str,
    extra_claims: Optional[Dict[str, Any]] = None,
    settings: Optional[Settings] = None,
) -> str:
    """Create a signed HS256 JWT token."""
    cfg = settings or get_settings()
    now = int(time.time())
    payload: Dict[str, Any] = {
        "sub": subject,
        "iat": now,
        "exp": now + (cfg.ACCESS_TOKEN_EXPIRE_MINUTES * 60),
    }
    if extra_claims:
        payload.update(extra_claims)

    header_b64 = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(cfg.JWT_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str, settings: Optional[Settings] = None) -> Dict[str, Any]:
    """Verify and decode an HS256 JWT token."""
    cfg = settings or get_settings()
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token structure")
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(cfg.JWT_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(_b64url_decode(sig_b64), expected_sig):
        raise ValueError("Invalid token signature")
    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token has expired")
    return payload


class APIKeyEncryptor:
    """Encrypt and decrypt per-user brokerage & LLM API keys using AES-256-GCM (with Fernet backward compatibility)."""

    PREFIX = "aes256gcm$"

    def __init__(self, master_key: Optional[str] = None, settings: Optional[Settings] = None):
        cfg = settings or get_settings()
        raw_key = master_key or cfg.ENCRYPTION_MASTER_KEY
        if raw_key:
            # Derive a 32-byte AES-256 key deterministically via SHA-256 of master_key
            self._aes_key = hashlib.sha256(raw_key.encode("utf-8")).digest()
            try:
                self._fernet: Optional[Fernet] = Fernet(raw_key.encode("utf-8"))
            except Exception:
                self._fernet = Fernet(base64.urlsafe_b64encode(self._aes_key))
        else:
            self._aes_key = hashlib.sha256(cfg.JWT_SECRET_KEY.encode("utf-8")).digest()
            self._fernet = Fernet(base64.urlsafe_b64encode(self._aes_key))
        self._aesgcm = AESGCM(self._aes_key)

    def encrypt(self, plaintext: str) -> str:
        """Encrypt plaintext with AES-256-GCM using a 96-bit random nonce."""
        nonce = os.urandom(12)
        ciphertext = self._aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
        return f"{self.PREFIX}{base64.urlsafe_b64encode(nonce + ciphertext).decode('ascii')}"

    def decrypt(self, token: str) -> str:
        """Decrypt AES-256-GCM token or legacy Fernet token."""
        if token.startswith(self.PREFIX):
            raw = base64.urlsafe_b64decode(token[len(self.PREFIX):].encode("ascii"))
            nonce, ciphertext = raw[:12], raw[12:]
            return self._aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")
        if self._fernet is not None:
            return self._fernet.decrypt(token.encode("utf-8")).decode("utf-8")
        raise ValueError("Unsupported ciphertext format")
