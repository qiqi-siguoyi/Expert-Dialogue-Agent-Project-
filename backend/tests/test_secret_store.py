import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.core.secrets import SecretCipher
from app.models import RuntimeModelConfig
from app.services.model_gateway import import_legacy_model_key


def test_secret_cipher_round_trips_without_exposing_plaintext():
    cipher = SecretCipher("test-master-key-with-at-least-32-characters")
    encrypted = cipher.encrypt("sk-live-secret")

    assert "sk-live-secret" not in encrypted
    assert cipher.decrypt(encrypted) == "sk-live-secret"


@pytest.mark.asyncio
async def test_legacy_key_is_encrypted_once(isolated_sessionmaker):
    settings = Settings(
        environment="test",
        deepseek_api_key="sk-legacy-secret",
        secret_encryption_key="test-master-key-with-at-least-32-characters",
    )
    cipher = SecretCipher(settings.secret_encryption_key)

    async with isolated_sessionmaker() as session:
        await import_legacy_model_key(session, cipher, settings)
        first = await session.scalar(select(RuntimeModelConfig))
        await import_legacy_model_key(session, cipher, settings)
        second = await session.scalar(select(RuntimeModelConfig))

    assert first is not None
    assert second is not None
    assert first.api_key_ciphertext == second.api_key_ciphertext
    assert "sk-legacy-secret" not in first.api_key_ciphertext
    assert cipher.decrypt(first.api_key_ciphertext) == "sk-legacy-secret"
