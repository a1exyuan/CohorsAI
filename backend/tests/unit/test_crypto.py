import pytest
from unittest.mock import patch


@pytest.fixture
def fernet_key():
    from cryptography.fernet import Fernet

    return Fernet.generate_key().decode()


def test_encrypt_decrypt_roundtrip(fernet_key: str) -> None:
    with patch("app.core.config.settings") as mock_settings:
        mock_settings.encryption_key = fernet_key
        from app.core.crypto import EncryptedStr

        col_type = EncryptedStr()
        original = "user@example.com"
        encrypted = col_type.process_bind_param(original, dialect=None)  # type: ignore[arg-type]
        assert encrypted is not None
        assert encrypted != original
        decrypted = col_type.process_result_value(encrypted, dialect=None)  # type: ignore[arg-type]
        assert decrypted == original


def test_encrypt_none_returns_none(fernet_key: str) -> None:
    with patch("app.core.config.settings") as mock_settings:
        mock_settings.encryption_key = fernet_key
        from app.core.crypto import EncryptedStr

        col_type = EncryptedStr()
        assert col_type.process_bind_param(None, dialect=None) is None  # type: ignore[arg-type]
        assert col_type.process_result_value(None, dialect=None) is None  # type: ignore[arg-type]


def test_encrypted_value_is_not_plaintext(fernet_key: str) -> None:
    with patch("app.core.config.settings") as mock_settings:
        mock_settings.encryption_key = fernet_key
        from app.core.crypto import EncryptedStr

        col_type = EncryptedStr()
        original = "sensitive data"
        encrypted = col_type.process_bind_param(original, dialect=None)  # type: ignore[arg-type]
        assert original not in (encrypted or "")
