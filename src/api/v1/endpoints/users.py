from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.database import get_async_session
from src.models.user import UserSettings
from src.schemas.user import (
    UserCreateSchema,
    UserReadSchema,
    UserReplaceSchema,
    UserUpdateSchema,
)
from src.services.user import (
    InvalidUserDataError,
    UserAlreadyExistsError,
    UserConflictError,
    UserNotFoundError,
    UserService,
)

router = APIRouter(prefix="/users", tags=["Users"])


def get_user_service(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> UserService:
    return UserService(session)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]


@router.post(
    "/",
    response_model=UserReadSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Создать нового пользователя",
)
async def create_user(
    data: UserCreateSchema,
    service: UserServiceDep,
) -> UserReadSchema:
    try:
        return await service.create(data)
    except UserAlreadyExistsError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
    except InvalidUserDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.get(
    "/",
    response_model=list[UserReadSchema],
    summary="Получить список пользователей",
)
async def get_users(
    service: UserServiceDep,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить")] = 0,
    limit: Annotated[int, Query(ge=1, le=100, description="Лимит записей")] = 100,
) -> list[UserReadSchema]:
    return await service.get_all(skip=skip, limit=limit)


@router.get(
    "/{user_id}",
    response_model=UserReadSchema,
    summary="Получить пользователя по ID",
)
async def get_user_by_id(
    user_id: Annotated[int, Path(gt=0, description="ID пользователя")],
    service: UserServiceDep,
) -> UserReadSchema:
    try:
        return await service.get_by_id(user_id)
    except UserNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e


@router.get(
    "/by-username/{username}",
    response_model=UserReadSchema,
    summary="Получить пользователя по username",
)
async def get_user_by_username(
    username: Annotated[
        str,
        Path(
            min_length=UserSettings.USERNAME_MIN_LENGTH,
            max_length=UserSettings.USERNAME_MAX_LENGTH,
        ),
    ],
    service: UserServiceDep,
) -> UserReadSchema:
    try:
        return await service.get_by_username(username)
    except UserNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e


@router.put(
    "/{user_id}",
    response_model=UserReadSchema,
    summary="Полностью заменить данные пользователя (PUT)",
)
async def replace_user(
    user_id: Annotated[int, Path(gt=0)],
    data: UserReplaceSchema,
    service: UserServiceDep,
) -> UserReadSchema:
    try:
        return await service.replace(user_id, data)
    except UserNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except UserAlreadyExistsError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
    except InvalidUserDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.patch(
    "/{user_id}",
    response_model=UserReadSchema,
    summary="Частично обновить данные пользователя (PATCH)",
)
async def update_user(
    user_id: Annotated[int, Path(gt=0)],
    data: UserUpdateSchema,
    service: UserServiceDep,
) -> UserReadSchema:
    try:
        return await service.update(user_id, data)
    except UserNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except UserAlreadyExistsError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
    except InvalidUserDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить пользователя",
)
async def delete_user(
    user_id: Annotated[int, Path(gt=0)],
    service: UserServiceDep,
) -> None:
    try:
        await service.delete(user_id)
    except UserNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except UserConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
