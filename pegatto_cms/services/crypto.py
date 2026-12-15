"""AES-256-GCM credential encryption for Pegatto SMTP configurations."""

import base64
import binascii
import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

PREFIX = "enc:v1:"
KEY_SALT = b"pegatto-email-config-v1"
IV_LENGTH_BYTES = 12
AUTH_TAG_LENGTH_BYTES = 16

_DERIVED_KEY_CACHE: dict[str, bytes] = {}


def _get_django_secret_key() -> str:
    try:
        return (getattr(settings, "SECRET_KEY", "") or "").strip()
    except ImproperlyConfigured:
        return ""


def _derive_key(key_material: str | None = None) -> bytes:
    """Derive a 32-byte AES-256 key via scrypt from explicit material, env, or SECRET_KEY."""
    secret = (
        (key_material or "").strip()
        or (os.getenv("PEGATTO_EMAIL_ENCRYPTION_KEY") or "").strip()
        or _get_django_secret_key()
    )
    if not secret:
        raise ValueError("Encryption key material is required.")

    cached = _DERIVED_KEY_CACHE.get(secret)
    if cached is not None:
        return cached

    derived = hashlib.scrypt(
        secret.encode("utf-8"),
        salt=KEY_SALT,
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    _DERIVED_KEY_CACHE[secret] = derived
    return derived


def is_encrypted_secret(value: str) -> bool:
    """Return True if value carries the enc:v1: ciphertext prefix."""
    return isinstance(value, str) and value.startswith(PREFIX)


def encrypt_secret(plaintext: str, key_material: str | None = None) -> str:
    """Encrypt plaintext with AES-256-GCM and return enc:v1:<iv>:<tag>:<ct>."""
    if not plaintext:
        raise ValueError("Cannot encrypt an empty secret.")

    key = _derive_key(key_material)
    iv = os.urandom(IV_LENGTH_BYTES)
    encrypted_with_tag = AESGCM(key).encrypt(iv, plaintext.encode("utf-8"), None)
    ciphertext = encrypted_with_tag[:-AUTH_TAG_LENGTH_BYTES]
    auth_tag = encrypted_with_tag[-AUTH_TAG_LENGTH_BYTES:]

    iv_b64 = base64.b64encode(iv).decode("ascii")
    tag_b64 = base64.b64encode(auth_tag).decode("ascii")
    ct_b64 = base64.b64encode(ciphertext).decode("ascii")
    return f"{PREFIX}{iv_b64}:{tag_b64}:{ct_b64}"


def decrypt_secret(encrypted: str, key_material: str | None = None) -> str:
    """Decrypt an enc:v1:<iv>:<tag>:<ct> token back to plaintext UTF-8."""
    if not is_encrypted_secret(encrypted):
        raise ValueError("Invalid encrypted secret format.")

    parts = encrypted[len(PREFIX) :].split(":")
    if len(parts) != 3:
        raise ValueError("Invalid encrypted secret format.")

    iv_b64, tag_b64, ct_b64 = parts
    try:
        iv = base64.b64decode(iv_b64, validate=True)
        auth_tag = base64.b64decode(tag_b64, validate=True)
        ciphertext = base64.b64decode(ct_b64, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Failed to decode encrypted secret.") from exc

    if len(iv) != IV_LENGTH_BYTES or len(auth_tag) != AUTH_TAG_LENGTH_BYTES:
        raise ValueError("Invalid encrypted secret format.")

    try:
        key = _derive_key(key_material)
        plaintext_bytes = AESGCM(key).decrypt(iv, ciphertext + auth_tag, None)
        return plaintext_bytes.decode("utf-8")
    except (InvalidTag, UnicodeDecodeError) as exc:
        raise ValueError(
            "Failed to decrypt stored email secret. Verify PEGATTO_EMAIL_ENCRYPTION_KEY / SECRET_KEY."
        ) from exc
