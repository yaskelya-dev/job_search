from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.database import get_async_session as get_async_session
from src.schemas.resume import (
    ResumeCreateSchema,
    ResumeReadSchema,
    ResumeReplaceSchema,
    ResumeUpdateSchema,
)
from src.services.resume import (
    InvalidResumeDataError,
    ResumeNotFoundError,
    ResumeService,
)
from src.services.user import UserNotFoundError

router = APIRouter(prefix="/resumes", tags=["Resumes"])


# Dependency Injection для сервиса
def get_resume_service(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> ResumeService:
    return ResumeService(session)


ResumeServiceDep = Annotated[ResumeService, Depends(get_resume_service)]


@router.post(
    "/",
    response_model=ResumeReadSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Создать новое резюме",
)
async def create_resume(
    user_id: Annotated[int, Query(gt=0, description="ID владельца резюме")],
    data: ResumeCreateSchema,
    service: ResumeServiceDep,
) -> ResumeReadSchema:
    try:
        return await service.create(user_id=user_id, data=data)
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except InvalidResumeDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.get(
    "/",
    response_model=list[ResumeReadSchema],
    status_code=status.HTTP_200_OK,
    summary="Получить список резюме",
)
async def get_resumes(
    service: ResumeServiceDep,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить")] = 0,
    limit: Annotated[int, Query(ge=1, le=100, description="Лимит записей")] = 100,
) -> list[ResumeReadSchema]:
    return await service.get_all(skip=skip, limit=limit)


@router.get(
    "/{resume_id}",
    response_model=ResumeReadSchema,
    status_code=status.HTTP_200_OK,
    summary="Получить резюме по ID",
)
async def get_resume_by_id(
    resume_id: Annotated[int, Path(gt=0, description="ID резюме")],
    service: ResumeServiceDep,
) -> ResumeReadSchema:
    try:
        return await service.get_by_id(resume_id)
    except ResumeNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.get(
    "/by-user/{user_id}",
    response_model=list[ResumeReadSchema],
    status_code=status.HTTP_200_OK,
    summary="Получить все резюме пользователя",
)
async def get_resumes_by_user_id(
    user_id: Annotated[int, Path(gt=0, description="ID пользователя")],
    service: ResumeServiceDep,
    skip: Annotated[int, Query(ge=0, description="Сколько записей пропустить")] = 0,
    limit: Annotated[int, Query(ge=1, le=100, description="Лимит записей")] = 100,
) -> list[ResumeReadSchema]:
    try:
        return await service.get_by_user_id(user_id=user_id, skip=skip, limit=limit)
    except UserNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


@router.put(
    "/{resume_id}",
    response_model=ResumeReadSchema,
    status_code=status.HTTP_200_OK,
    summary="Полностью заменить данные резюме (PUT)",
)
async def replace_resume(
    resume_id: Annotated[int, Path(gt=0, description="ID резюме")],
    data: ResumeReplaceSchema,
    service: ResumeServiceDep,
) -> ResumeReadSchema:
    try:
        return await service.replace(resume_id, data)
    except ResumeNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except InvalidResumeDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.patch(
    "/{resume_id}",
    response_model=ResumeReadSchema,
    status_code=status.HTTP_200_OK,
    summary="Частично обновить данные резюме (PATCH)",
)
async def update_resume(
    resume_id: Annotated[int, Path(gt=0, description="ID резюме")],
    data: ResumeUpdateSchema,
    service: ResumeServiceDep,
) -> ResumeReadSchema:
    try:
        return await service.update(resume_id, data)
    except ResumeNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except InvalidResumeDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e


@router.delete(
    "/{resume_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить резюме",
)
async def delete_resume(
    resume_id: Annotated[int, Path(gt=0, description="ID резюме")],
    service: ResumeServiceDep,
) -> None:
    try:
        await service.delete(resume_id)
    except ResumeNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
