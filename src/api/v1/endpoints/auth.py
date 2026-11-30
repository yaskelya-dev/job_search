from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import APIKeyCookie
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings as app_settings
from src.database.database import get_async_session as get_async_session
from src.models.user import UserORM
from src.schemas.auth import LoginSchema, LogoutResponseSchema
from src.schemas.user import UserReadSchema
from src.services.auth import (
    AuthService,
    InvalidCredentialsError,
    UnauthorizedError,
)

router = APIRouter(prefix="/auth", tags=["Auth"])

cookie_scheme = APIKeyCookie(name=app_settings.AUTH.SESSION_COOKIE_NAME, auto_error=False)
CookieTokenDep = Annotated[str | None, Depends(cookie_scheme)]


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> AuthService:
    return AuthService(
        session=session,
        secret_key=app_settings.AUTH.AUTH_SECRET_KEY,
        max_age_seconds=app_settings.AUTH.COOKIE_MAX_AGE_SECONDS,
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(
    auth_service: AuthServiceDep,
    session_token: CookieTokenDep,
) -> UserORM:
    try:
        return await auth_service.get_current_user(session_token)
    except UnauthorizedError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
        ) from e


CurrentUserDep = Annotated[UserORM, Depends(get_current_user)]


@router.post(
    "/login",
    response_model=UserReadSchema,
    status_code=status.HTTP_200_OK,
    summary="Войти и записать подписанную cookie",
)
async def login(
    data: LoginSchema,
    response: Response,
    auth_service: AuthServiceDep,
) -> UserReadSchema:
    try:
        token, user = await auth_service.login(data)
    except InvalidCredentialsError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
        ) from e

    response.set_cookie(
        key=app_settings.AUTH.SESSION_COOKIE_NAME,
        value=token,
        max_age=auth_service.max_age_seconds,
        httponly=True,
        samesite="lax",
        secure=False,  # На HTTPS в продакшене поставить True
        path="/",
    )
    return user


@router.post(
    "/logout",
    response_model=LogoutResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Выйти (удалить cookie в браузере)",
)
async def logout(response: Response) -> LogoutResponseSchema:
    response.delete_cookie(
        key=app_settings.AUTH.SESSION_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=False,  # На HTTPS в продакшене поставить True
        path="/",
    )
    return LogoutResponseSchema()


@router.get(
    "/me",
    response_model=UserReadSchema,
    status_code=status.HTTP_200_OK,
    summary="Получить текущего пользователя",
)
async def get_me(current_user: CurrentUserDep) -> UserReadSchema:
    return UserReadSchema.model_validate(current_user)
