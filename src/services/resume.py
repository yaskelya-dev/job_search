from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.resume import ResumeORM
from src.repositories.resume import ResumeRepository
from src.repositories.user import UserRepository
from src.schemas.resume import (
    ResumeCreateSchema,
    ResumeReadSchema,
    ResumeReplaceSchema,
    ResumeUpdateSchema,
)
from src.services.exceptions import (
    EntityConflictError,
    EntityNotFoundError,
    InvalidEntityDataError,
)
from src.services.user import UserNotFoundError


class ResumeNotFoundError(EntityNotFoundError):
    """Выбрасывается, если резюме не найдено."""


class InvalidResumeDataError(InvalidEntityDataError):
    """Выбрасывается при некорректных данных резюме."""


class ResumeService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = ResumeRepository(session)
        self.user_repo = UserRepository(session)

    async def _get_resume_or_raise(self, resume_id: int) -> ResumeORM:
        resume = await self.repo.get_by_id(resume_id)
        if resume is None:
            raise ResumeNotFoundError(f"Резюме с id {resume_id} не найдено")
        return resume

    async def _ensure_user_exists(self, user_id: int) -> None:
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError(f"Нет пользователя с id {user_id}")

    async def _commit_and_refresh(
        self,
        resume: ResumeORM,
        *,
        conflict_error: Exception | None = None,
    ) -> ResumeReadSchema:
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            if conflict_error is not None:
                raise conflict_error from exc
            raise EntityConflictError(
                "Нарушено ограничение уникальности или целостности данных"
            ) from exc

        await self.session.refresh(resume)
        return ResumeReadSchema.model_validate(resume)

    async def get_by_id(self, resume_id: int) -> ResumeReadSchema:
        resume = await self._get_resume_or_raise(resume_id)
        return ResumeReadSchema.model_validate(resume)

    async def get_all(self, skip: int = 0, limit: int = 100) -> list[ResumeReadSchema]:
        resumes = await self.repo.get_all(offset=skip, limit=limit)
        return [ResumeReadSchema.model_validate(resume) for resume in resumes]

    async def get_by_user_id(
        self, user_id: int, skip: int = 0, limit: int = 100
    ) -> list[ResumeReadSchema]:
        await self._ensure_user_exists(user_id)
        resumes = await self.repo.get_by_user_id(
            user_id=user_id, offset=skip, limit=limit
        )
        return [ResumeReadSchema.model_validate(resume) for resume in resumes]

    async def get_by_title(self, title: str) -> list[ResumeReadSchema]:
        cleaned = title.strip()
        if not cleaned:
            raise InvalidResumeDataError("Строка поиска title не может быть пустой")
        resumes = await self.repo.get_by_title(cleaned)
        return [ResumeReadSchema.model_validate(resume) for resume in resumes]

    async def create(
        self, user_id: int, data: ResumeCreateSchema
    ) -> ResumeReadSchema:
        await self._ensure_user_exists(user_id)

        resume = ResumeORM(
            title=data.title,
            description=data.description,
            content=data.content,
            user_id=user_id,
        )
        created_resume = await self.repo.create(resume)
        return await self._commit_and_refresh(
            created_resume,
            conflict_error=UserNotFoundError(f"Нет пользователя с id {user_id}"),
        )

    async def replace(
        self, resume_id: int, data: ResumeReplaceSchema
    ) -> ResumeReadSchema:
        resume = await self._get_resume_or_raise(resume_id)
        updated_resume = await self.repo.update(resume, data.model_dump())
        return await self._commit_and_refresh(updated_resume)

    async def update(
        self, resume_id: int, data: ResumeUpdateSchema
    ) -> ResumeReadSchema:
        resume = await self._get_resume_or_raise(resume_id)

        up_data = data.model_dump(exclude_unset=True)
        if not up_data:
            return ResumeReadSchema.model_validate(resume)

        if "title" in up_data and up_data["title"] is None:
            raise InvalidResumeDataError("Title не может быть пустым")

        if "content" in up_data and up_data["content"] is None:
            raise InvalidResumeDataError("Content не может быть пустым")

        updated_resume = await self.repo.update(resume, up_data)
        return await self._commit_and_refresh(updated_resume)

    async def delete(self, resume_id: int) -> None:
        resume = await self._get_resume_or_raise(resume_id)
        await self.repo.delete(resume)
        await self.session.commit()
