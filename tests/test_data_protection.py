from __future__ import annotations

import base64
import secrets

import pytest

from support import project_imports


@pytest.fixture(autouse=True)
def encryption_key(monkeypatch):
    encoded = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", encoded)
    monkeypatch.delenv("DATA_ENCRYPTION_KEY_FILE", raising=False)


@pytest.mark.parametrize(
    "project_dir", ["flask_admin_backend", "flask_discussion_backend"]
)
def test_aes_gcm_round_trip_is_randomized_and_field_bound(project_dir):
    with project_imports(project_dir):
        from app.security_utils.data_protection import (
            DataProtectionError,
            decrypt_value,
            encrypt_value,
            is_encrypted,
        )

        first = encrypt_value("Alice 测试", "user_name")
        second = encrypt_value("Alice 测试", "user_name")

        assert first != second
        assert is_encrypted(first)
        assert decrypt_value(first, "user_name") == "Alice 测试"
        with pytest.raises(DataProtectionError):
            decrypt_value(first, "admin_name")


def test_tampering_plaintext_and_invalid_configuration_fail_closed(monkeypatch):
    with project_imports("flask_admin_backend"):
        from app.security_utils.data_protection import (
            DataProtectionError,
            TOKEN_PREFIX,
            decrypt_value,
            encrypt_value,
            validate_configuration,
        )

        token = encrypt_value("protected", "user_email")
        encoded = token[len(TOKEN_PREFIX) :]
        payload = bytearray(
            base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        )
        payload[-1] ^= 1
        tampered = TOKEN_PREFIX + base64.urlsafe_b64encode(payload).decode().rstrip("=")

        with pytest.raises(DataProtectionError):
            decrypt_value(tampered, "user_email")
        with pytest.raises(DataProtectionError, match="plaintext"):
            decrypt_value("alice@example.com", "user_email")
        assert (
            decrypt_value("alice@example.com", "user_email", allow_plaintext=True)
            == "alice@example.com"
        )

        monkeypatch.delenv("DATA_ENCRYPTION_KEY")
        with pytest.raises(DataProtectionError, match="not configured"):
            validate_configuration()


def test_blind_indexes_are_normalized_deterministic_and_field_scoped():
    with project_imports("flask_discussion_backend"):
        from app.security_utils.data_protection import blind_index

        first = blind_index("  Alice@Example.COM  ", "user_email")
        assert first == blind_index("alice@example.com", "user_email")
        assert first != blind_index("alice@example.com", "admin_email")
        assert len(first) == 64


@pytest.mark.parametrize(
    "malformed", ["enc:v1:", "enc:v1:a", "enc:v1:***", "enc:v1:%%%%", "enc:v1:AA"]
)
def test_malformed_ciphertext_always_raises_controlled_error(malformed):
    with project_imports("flask_admin_backend"):
        from app.security_utils.data_protection import DataProtectionError, decrypt_value

        with pytest.raises(DataProtectionError):
            decrypt_value(malformed, "user_email")


def test_plaintext_that_looks_like_a_token_is_still_encrypted_on_write():
    with project_imports("flask_discussion_backend"):
        from app.security_utils.data_protection import decrypt_value, encrypt_value

        plaintext = "enc:v1:not-actually-ciphertext"
        protected = encrypt_value(plaintext, "user_name")

        assert protected != plaintext
        assert decrypt_value(protected, "user_name") == plaintext


def test_decrypt_row_handles_aliases_and_mixed_public_program_values():
    with project_imports("flask_admin_backend"):
        from app.security_utils.data_protection import decrypt_row, encrypt_value

        row = decrypt_row(
            {
                "user_email": encrypt_value("alice@example.com", "user_email"),
                "author": encrypt_value("Alice", "user_name"),
                "program_name": "enc:v1:public-catalogue-value",
            }
        )

        assert row == {
            "user_email": "alice@example.com",
            "author": "Alice",
            "program_name": "enc:v1:public-catalogue-value",
        }

        protected_program = encrypt_value("Security", "user_program")
        assert decrypt_row(
            {
                "program_name": protected_program,
                "_protected_program_name": 1,
            }
        ) == {"program_name": "Security"}
