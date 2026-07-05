from __future__ import annotations

import base64
import os

import pytest

from support import project_imports


def test_key_is_created_once_and_reused_without_rotation(tmp_path):
    with project_imports("flask_admin_backend"):
        from app.security_utils.key_init import initialize_key

        key_file = tmp_path / "secrets" / "data_encryption_key"
        assert initialize_key(str(key_file)) is True
        first = key_file.read_text(encoding="ascii")
        assert len(base64.urlsafe_b64decode(first)) == 32

        assert initialize_key(str(key_file)) is False
        assert key_file.read_text(encoding="ascii") == first
        if os.name != "nt":
            assert key_file.stat().st_mode & 0o777 == 0o600


def test_existing_invalid_key_is_rejected_instead_of_replaced(tmp_path):
    with project_imports("flask_admin_backend"):
        from app.security_utils.key_init import KeyInitializationError, initialize_key

        key_file = tmp_path / "data_encryption_key"
        key_file.write_text("not-a-valid-key", encoding="ascii")

        with pytest.raises(KeyInitializationError, match="valid base64"):
            initialize_key(str(key_file))
        assert key_file.read_text(encoding="ascii") == "not-a-valid-key"
