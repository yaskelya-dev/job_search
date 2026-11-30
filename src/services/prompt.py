from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.prompt import PromptORM
from src.repositories.prompt import PromptRepository
from src.repositories.user import UserRepository
from src.schemas.prompt import (
    PromptCreateSchema,
    PromptReadSchema,
    PromptReplaceSchema,
    PromptUpdateSchema,
)
from src.services.exceptions import (
    EntityConflictError,
    EntityNotFoundError,
    InvalidEntityDataError,
)
from src.services.user import UserNotFoundError


class PromptNotFoundError(EntityNotFoundError):
    """Выбрасывается, если промпт не найден."""


class InvalidPromptDataError(InvalidEntityDataError):
    """Выбрасывается при некорректных данных промпта."""


class PromptService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = PromptRepository(session)
        self.user_repo = UserRepository(session)

    async def _get_prompt_or_raise(self, prompt_id: int) -> PromptORM:
        prompt = await self.repo.get_by_id(prompt_id)
        if prompt is None:
            raise PromptNotFoundError(f"Промпт с id {prompt_id} не найден")
        return prompt

    async def _ensure_user_exists(self, user_id: int) -> None:
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError(f"Нет пользователя с id {user_id}")

    async def _commit_and_refresh(
        self,
        prompt: PromptORM,
        *,
        conflict_error: Exception | None = None,
    ) -> PromptReadSchema:
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            if conflict_error is not None:
                raise conflict_error from exc
            raise EntityConflictError(
                "Нарушено ограничение уникальности или целостности данных"
            ) from exc

        await self.session.refresh(prompt)
        return PromptReadSchema.model_validate(prompt)

    async def get_by_id(self, prompt_id: int) -> PromptReadSchema:
        prompt = await self._get_prompt_or_raise(prompt_id)
        return PromptReadSchema.model_validate(prompt)

    async def get_all(self, skip: int = 0, limit: int = 100) -> list[PromptReadSchema]:
        prompts = await self.repo.get_all(offset=skip, limit=limit)
        return [PromptReadSchema.model_validate(prompt) for prompt in prompts]

    async def get_by_user_id(
        self, user_id: int, skip: int = 0, limit: int = 100
    ) -> list[PromptReadSchema]:
        await self._ensure_user_exists(user_id)
        prompts = await self.repo.get_by_user_id(
            user_id=user_id, offset=skip, limit=limit
        )
        return [PromptReadSchema.model_validate(prompt) for prompt in prompts]

    async def get_by_title(self, title: str) -> list[PromptReadSchema]:
        cleaned = title.strip()
        if not cleaned:
            raise InvalidPromptDataError("Строка поиска title не может быть пустой")
        prompts = await self.repo.get_by_title(cleaned)
        return [PromptReadSchema.model_validate(prompt) for prompt in prompts]

    async def create(
        self, user_id: int, data: PromptCreateSchema
    ) -> PromptReadSchema:
        await self._ensure_user_exists(user_id)

        prompt = PromptORM(
            title=data.title,
            description=data.description,
            content=data.content,
            user_id=user_id,
        )
        created_prompt = await self.repo.create(prompt)
        return await self._commit_and_refresh(
            created_prompt,
            conflict_error=UserNotFoundError(f"Нет пользователя с id {user_id}"),
        )

    async def replace(
        self, prompt_id: int, data: PromptReplaceSchema
    ) -> PromptReadSchema:
        prompt = await self._get_prompt_or_raise(prompt_id)
        updated_prompt = await self.repo.update(prompt, data.model_dump())
        return await self._commit_and_refresh(updated_prompt)

    async def update(
        self, prompt_id: int, data: PromptUpdateSchema
    ) -> PromptReadSchema:
        prompt = await self._get_prompt_or_raise(prompt_id)

        up_data = data.model_dump(exclude_unset=True)
        if not up_data:
            return PromptReadSchema.model_validate(prompt)

        if "title" in up_data and up_data["title"] is None:
            raise InvalidPromptDataError("Title не может быть пустым")

        if "content" in up_data and up_data["content"] is None:
            raise InvalidPromptDataError("Content не может быть пустым")

        updated_prompt = await self.repo.update(prompt, up_data)
        return await self._commit_and_refresh(updated_prompt)

    async def delete(self, prompt_id: int) -> None:
        prompt = await self._get_prompt_or_raise(prompt_id)
        await self.repo.delete(prompt)
        await self.session.commit()
