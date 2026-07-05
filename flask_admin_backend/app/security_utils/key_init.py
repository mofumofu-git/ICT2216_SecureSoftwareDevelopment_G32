"""Create and validate the persistent data-encryption key on first startup."""

from __future__ import annotations

import base64
import os
import secrets


KEY_BYTES = 32
DEFAULT_KEY_FILE = "/run/secrets/data_encryption_key"


class KeyInitializationError(RuntimeError):
    """Raised when an existing persistent key is missing or malformed."""


def _decode_key(encoded: str) -> bytes:
    try:
        raw_key = base64.b64decode(encoded, altchars=b"-_", validate=True)
    except (TypeError, ValueError) as exc:
        raise KeyInitializationError("The persistent encryption key is not valid base64.") from exc
    if len(raw_key) != KEY_BYTES:
        raise KeyInitializationError(
            "The persistent encryption key must decode to exactly 32 bytes."
        )
    return raw_key


def initialize_key(path: str = DEFAULT_KEY_FILE) -> bool:
    """Create the key once; return True when created and False when reused."""
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, mode=0o700, exist_ok=True)

    if os.path.exists(path):
        try:
            with open(path, encoding="ascii") as handle:
                _decode_key(handle.read().strip())
            os.chmod(path, 0o600)
        except OSError as exc:
            raise KeyInitializationError("Unable to read the persistent encryption key.") from exc
        return False

    encoded = base64.urlsafe_b64encode(secrets.token_bytes(KEY_BYTES)).decode("ascii")
    descriptor = None
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        payload = encoded.encode("ascii")
        offset = 0
        while offset < len(payload):
            written = os.write(descriptor, payload[offset:])
            if written <= 0:
                raise OSError("Encryption key write did not complete.")
            offset += written
        os.fsync(descriptor)
    except FileExistsError:
        # Another initializer won the race. Validate rather than overwrite it.
        return initialize_key(path)
    except OSError as exc:
        if descriptor is not None:
            os.close(descriptor)
            descriptor = None
        try:
            os.unlink(path)
        except OSError:
            pass
        raise KeyInitializationError("Unable to create the persistent encryption key.") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)

    _decode_key(encoded)
    return True


def main() -> None:
    path = os.environ.get("DATA_ENCRYPTION_KEY_FILE", DEFAULT_KEY_FILE)
    created = initialize_key(path)
    state = "created" if created else "validated"
    print(f"Persistent data-encryption key {state}; key material was not displayed.")


if __name__ == "__main__":
    main()
