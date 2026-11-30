from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.database import get_async_session as get_async_session
from src.schemas.prompt import (
    PromptCreateSchema,
    PromptReadSchema,
    PromptReplaceSchema,
    PromptUpdateSchema,
)
from src.services.prompt import (
    InvalidPromptDataError,
    PromptNotFoundError,
    PromptService,
)
from src.services.user import UserNotFoundError

router = APIRouter(prefix="/prompts", tags=["Prompts"])


def get_prompt_service(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> PromptService:
    return PromptService(session)


PromptServiceDep = Annotated[PromptService, Depends(get_prompt_service)]


@router.post(
    "/",
    response_model=PromptReadSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Создать новый промпт",
)
async def create_prompt(
    user_id: Annotated[int, Query(gt=0, description="ID владельца промпта")],
    data: PromptCreateSchema,
    service: PromptServiceDep,
) -> PromptReadSchema:
    try:
        return await service.create(user_id=user_id, data=data)
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except InvalidPromptDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.get(
    "/",
    response_model=list[PromptReadSchema],
    status_code=status.HTTP_200_OK,
    summary="Получить список промптов",
)
async def get_prompts(
    service: PromptServiceDep,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить")] = 0,
    limit: Annotated[int, Query(ge=1, le=100, description="Лимит записей")] = 100,
) -> list[PromptReadSchema]:
    return await service.get_all(skip=skip, limit=limit)


@router.get(
    "/{prompt_id}",
    response_model=PromptReadSchema,
    status_code=status.HTTP_200_OK,
    summary="Получить промпт по ID",
)
async def get_prompt_by_id(
    prompt_id: Annotated[int, Path(gt=0, description="ID промпта")],
    service: PromptServiceDep,
) -> PromptReadSchema:
    try:
        return await service.get_by_id(prompt_id)
    except PromptNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.get(
    "/by-user/{user_id}",
    response_model=list[PromptReadSchema],
    status_code=status.HTTP_200_OK,
    summary="Получить все промпты пользователя",
)
async def get_prompts_by_user_id(
    user_id: Annotated[int, Path(gt=0, description="ID пользователя")],
    service: PromptServiceDep,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить")] = 0,
    limit: Annotated[int, Query(ge=1, le=100, description="Лимит записей")] = 100,
) -> list[PromptReadSchema]:
    try:
        return await service.get_by_user_id(user_id=user_id, skip=skip, limit=limit)
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.put(
    "/{prompt_id}",
    response_model=PromptReadSchema,
    status_code=status.HTTP_200_OK,
    summary="Полностью заменить данные промпта (PUT)",
)
async def replace_prompt(
    prompt_id: Annotated[int, Path(gt=0, description="ID промпта")],
    data: PromptReplaceSchema,
    service: PromptServiceDep,
) -> PromptReadSchema:
    try:
        return await service.replace(prompt_id, data)
    except PromptNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except InvalidPromptDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.patch(
    "/{prompt_id}",
    response_model=PromptReadSchema,
    status_code=status.HTTP_200_OK,
    summary="Частично обновить данные промпта (PATCH)",
)
async def update_prompt(
    prompt_id: Annotated[int, Path(gt=0, description="ID промпта")],
    data: PromptUpdateSchema,
    service: PromptServiceDep,
) -> PromptReadSchema:
    try:
        return await service.update(prompt_id, data)
    except PromptNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except InvalidPromptDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.delete(
    "/{prompt_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить промпт",
)
async def delete_prompt(
    prompt_id: Annotated[int, Path(gt=0, description="ID промпта")],
    service: PromptServiceDep,
) -> None:
    try:
        await service.delete(prompt_id)
    except PromptNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
