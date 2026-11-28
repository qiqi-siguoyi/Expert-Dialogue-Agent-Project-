from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_admin
from app.core.database import get_db
from app.core.secrets import SecretCipher
from app.models import RuntimeModelConfig, SystemSettings, User
from app.schemas.model_admin import (
    ModelConfigRead,
    ModelConfigUpdate,
    ModelTestResult,
    SystemSettingsRead,
    SystemSettingsUpdate,
)
from app.services.admin_users import record_admin_action
from app.services.model import (
    ModelAuthFailed,
    ModelNotConfigured,
    ModelRequestError,
    ModelUnavailable,
)
from app.services.model_gateway import (
    FIXED_MODEL_NAME,
    ModelRuntimeConfig,
    test_connection,
)
from app.services.system_settings import ensure_system_settings

router = APIRouter(
    prefix="/admin",
    tags=["admin-model"],
    dependencies=[Depends(current_admin)],
)


def _cipher(request: Request) -> SecretCipher:
    return SecretCipher(request.app.state.settings.secret_encryption_key)


async def _model_row(session: AsyncSession) -> RuntimeModelConfig:
    config = await session.scalar(
        select(RuntimeModelConfig).where(
            RuntimeModelConfig.singleton_key == "global"
        )
    )
    if config is None:
        config = RuntimeModelConfig(
            singleton_key="global",
            model_name=FIXED_MODEL_NAME,
        )
        session.add(config)
        await session.flush()
        await session.commit()
    return config


def _model_read(config: RuntimeModelConfig) -> ModelConfigRead:
    return ModelConfigRead(
        base_url=config.base_url,
        model_name=FIXED_MODEL_NAME,
        context_token_limit=config.context_token_limit,
        api_key_hint=config.api_key_hint,
        last_test_status=config.last_test_status,
    )


@router.get("/model", response_model=ModelConfigRead)
async def get_model_config(
    session: AsyncSession = Depends(get_db),
) -> ModelConfigRead:
    return _model_read(await _model_row(session))


@router.put("/model", response_model=ModelConfigRead)
async def update_model_config(
    payload: ModelConfigUpdate,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> ModelConfigRead:
    config = await _model_row(session)
    config.base_url = payload.base_url
    config.model_name = FIXED_MODEL_NAME
    config.context_token_limit = payload.context_token_limit
    if payload.api_key:
        cipher = _cipher(request)
        config.api_key_ciphertext = cipher.encrypt(payload.api_key)
        config.api_key_hint = f"****{payload.api_key[-4:]}"
        config.last_test_status = "untested"
    record_admin_action(
        session,
        actor=admin,
        action="model_config_updated",
        target_type="runtime_model",
        target_id=config.id,
        change_summary={
            "base_url": payload.base_url,
            "model_name": FIXED_MODEL_NAME,
            "context_token_limit": payload.context_token_limit,
            "api_key_changed": bool(payload.api_key),
        },
        source_ip=None,
    )
    await session.commit()
    await session.refresh(config)
    return _model_read(config)


@router.post("/model/test", response_model=ModelTestResult)
async def test_model_config(
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> ModelTestResult:
    config = await _model_row(session)
    result = ModelTestResult(status="success", message="模型连接正常。")
    try:
        if not config.api_key_ciphertext:
            raise ModelNotConfigured("尚未保存 API Key")
        runtime = ModelRuntimeConfig(
            base_url=config.base_url.rstrip("/"),
            api_key=_cipher(request).decrypt(config.api_key_ciphertext),
            context_token_limit=config.context_token_limit,
        )
        await test_connection(runtime)
    except ModelAuthFailed:
        result = ModelTestResult(
            status="auth_failed",
            message="模型服务认证失败，请检查 API Key。",
        )
    except ModelUnavailable:
        result = ModelTestResult(
            status="unavailable",
            message="模型服务暂时不可用，请检查服务地址与网络。",
        )
    except ModelNotConfigured:
        result = ModelTestResult(
            status="not_configured",
            message="尚未保存可用的模型凭据。",
        )
    except ModelRequestError:
        result = ModelTestResult(
            status="rejected",
            message="模型服务拒绝了连接测试请求。",
        )
    config.last_test_status = result.status
    record_admin_action(
        session,
        actor=admin,
        action="model_connection_tested",
        target_type="runtime_model",
        target_id=config.id,
        change_summary={"result": result.status},
        source_ip=None,
    )
    await session.commit()
    return result


@router.get("/settings", response_model=SystemSettingsRead)
async def get_system_settings(
    session: AsyncSession = Depends(get_db),
) -> SystemSettings:
    return await ensure_system_settings(session)


@router.put("/settings", response_model=SystemSettingsRead)
async def update_system_settings(
    payload: SystemSettingsUpdate,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> SystemSettings:
    settings = await ensure_system_settings(session)
    for field, value in payload.model_dump().items():
        setattr(settings, field, value)
    record_admin_action(
        session,
        actor=admin,
        action="usage_settings_updated",
        target_type="system_settings",
        target_id=settings.id,
        change_summary=payload.model_dump(),
        source_ip=None,
    )
    await session.commit()
    await session.refresh(settings)
    return settings
