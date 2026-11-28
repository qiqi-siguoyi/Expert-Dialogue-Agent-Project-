from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.secrets import SecretCipher
from app.models import RuntimeModelConfig


def _key_hint(value: str) -> str:
    return f"****{value[-4:]}" if len(value) >= 4 else "****"


async def import_legacy_model_key(
    session: AsyncSession,
    cipher: SecretCipher,
    settings: Settings,
) -> None:
    if not settings.deepseek_api_key:
        return
    config = await session.scalar(
        select(RuntimeModelConfig).where(
            RuntimeModelConfig.singleton_key == "global"
        )
    )
    if config is None:
        config = RuntimeModelConfig(
            singleton_key="global",
            base_url=settings.deepseek_base_url,
            model_name="4.1flash",
            context_token_limit=32_000,
        )
        session.add(config)
    if config.api_key_ciphertext:
        return
    config.api_key_ciphertext = cipher.encrypt(settings.deepseek_api_key)
    config.api_key_hint = _key_hint(settings.deepseek_api_key)
    await session.commit()
