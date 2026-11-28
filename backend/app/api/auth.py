from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.core.database import get_db
from app.core.security import enforce_rate_limit, issue_session, revoke_session
from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserRead
from app.services.auth import authenticate_user, register_user

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_rate_key(request: Request, action: str) -> str:
    client_ip = request.client.host if request.client else "unknown"
    return f"auth-rate:{action}:{client_ip}"


def _set_session_cookie(
    response: Response,
    request: Request,
    token: str,
) -> None:
    settings = request.app.state.settings
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_seconds,
        path="/",
    )


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> User:
    await enforce_rate_limit(
        request.app.state.redis,
        _client_rate_key(request, "register"),
        limit=10,
        window_seconds=60,
    )
    user = await register_user(
        session,
        email=str(payload.email),
        display_name=payload.display_name,
        password=payload.password,
    )
    token, _ = await issue_session(
        request.app.state.redis,
        user.id,
        request.app.state.settings,
    )
    _set_session_cookie(response, request, token)
    return user


@router.post("/login", response_model=UserRead)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> User:
    await enforce_rate_limit(
        request.app.state.redis,
        _client_rate_key(request, "login"),
        limit=10,
        window_seconds=60,
    )
    user = await authenticate_user(
        session,
        email=str(payload.email),
        password=payload.password,
    )
    token, _ = await issue_session(
        request.app.state.redis,
        user.id,
        request.app.state.settings,
    )
    _set_session_cookie(response, request, token)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    _user: User = Depends(current_user),
) -> Response:
    session_id = getattr(request.state, "session_id", None)
    if session_id:
        await revoke_session(request.app.state.redis, session_id)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        request.app.state.settings.session_cookie_name,
        path="/",
    )
    return response


@router.get("/me", response_model=UserRead)
async def me(user: User = Depends(current_user)) -> User:
    return user
