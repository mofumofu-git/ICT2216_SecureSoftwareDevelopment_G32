"""Authenticated application-layer encryption for sensitive database fields."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import unicodedata

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


TOKEN_PREFIX = "enc:v1:"
_KEY_BYTES = 32
_NONCE_BYTES = 12
_HKDF_SALT = b"CourseDiscuss/data-at-rest/v1"


class DataProtectionError(RuntimeError):
    """Raised when encryption is misconfigured or ciphertext is invalid."""


def _read_root_key() -> bytes:
    encoded = os.environ.get("DATA_ENCRYPTION_KEY", "").strip()
    key_file = os.environ.get("DATA_ENCRYPTION_KEY_FILE", "").strip()
    if not encoded and key_file:
        try:
            with open(key_file, encoding="ascii") as handle:
                encoded = handle.read().strip()
        except OSError as exc:
            raise DataProtectionError("Unable to read DATA_ENCRYPTION_KEY_FILE.") from exc
    if not encoded:
        raise DataProtectionError(
            "Data-at-rest encryption is not configured. Set DATA_ENCRYPTION_KEY "
            "or DATA_ENCRYPTION_KEY_FILE."
        )
    try:
        raw_key = base64.b64decode(encoded, altchars=b"-_", validate=True)
    except (ValueError, TypeError) as exc:
        raise DataProtectionError("DATA_ENCRYPTION_KEY must be valid base64.") from exc
    if len(raw_key) != _KEY_BYTES:
        raise DataProtectionError("DATA_ENCRYPTION_KEY must decode to exactly 32 bytes.")
    return raw_key


def _derive_key(purpose: bytes) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=_KEY_BYTES,
        salt=_HKDF_SALT,
        info=purpose,
    ).derive(_read_root_key())


def validate_configuration() -> None:
    """Fail closed at startup when the key is absent or malformed."""
    _derive_key(b"configuration-check")


def is_encrypted(value) -> bool:
    return isinstance(value, str) and value.startswith(TOKEN_PREFIX)


def encrypt_value(value, field: str) -> str:
    if value is None:
        return value
    if not isinstance(value, str):
        raise TypeError("Only text values can be encrypted.")
    nonce = os.urandom(_NONCE_BYTES)
    ciphertext = AESGCM(_derive_key(b"aes-256-gcm")).encrypt(
        nonce, value.encode("utf-8"), _associated_data(field)
    )
    token = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii").rstrip("=")
    return TOKEN_PREFIX + token


def decrypt_value(value, field: str, *, allow_plaintext: bool = False) -> str:
    if value is None:
        return value
    if not is_encrypted(value):
        if allow_plaintext:
            return value
        raise DataProtectionError(f"Protected field {field!r} contains plaintext data.")
    encoded = value[len(TOKEN_PREFIX) :]
    try:
        payload = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        if len(payload) <= _NONCE_BYTES:
            raise ValueError("ciphertext is too short")
        plaintext = AESGCM(_derive_key(b"aes-256-gcm")).decrypt(
            payload[:_NONCE_BYTES], payload[_NONCE_BYTES:], _associated_data(field)
        )
        return plaintext.decode("utf-8")
    except (InvalidTag, UnicodeDecodeError, ValueError) as exc:
        raise DataProtectionError(f"Unable to decrypt protected field {field!r}.") from exc


def blind_index(value: str, field: str) -> str:
    """Return a keyed normalized lookup value without revealing plaintext."""
    if not isinstance(value, str):
        raise TypeError("Only text values can be indexed.")
    normalized = unicodedata.normalize("NFKC", value).strip().casefold().encode("utf-8")
    scoped_value = field.encode("utf-8") + b"\0" + normalized
    return hmac.new(_derive_key(b"blind-index"), scoped_value, hashlib.sha256).hexdigest()


def decrypt_row(row):
    """Decrypt values returned under their database column or SQL alias."""
    if row is None or not isinstance(row, dict):
        return row
    result = dict(row)
    field_names = {
        "user_email": "user_email",
        "user_name": "user_name",
        "enrolled_program": "user_program",
        "cohort": "user_cohort",
        "author": "user_name",
        "author_program": "user_program",
        "author_cohort": "user_cohort",
        "reporter_name": "user_name",
        "admin_email": "admin_email",
        "admin_name": "admin_name",
    }
    for column, field in field_names.items():
        if column in result:
            result[column] = decrypt_value(result[column], field)
    protected_program_name = bool(result.pop("_protected_program_name", False))
    if protected_program_name and "program_name" in result:
        result["program_name"] = decrypt_value(result["program_name"], "user_program")
    if result.get("moderator_names"):
        names = [
            decrypt_value(item.strip(), "user_name")
            for item in result["moderator_names"].split(",")
        ]
        result["moderator_names"] = ", ".join(sorted(names, key=str.casefold))
    return result


def _associated_data(field: str) -> bytes:
    if not field:
        raise ValueError("An encryption field context is required.")
    return f"CourseDiscuss:{field}:v1".encode("utf-8")
