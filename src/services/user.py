from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import UserORM
from src.repositories.user import UserRepository
from src.schemas.user import (
    UserCreateSchema,
    UserReadSchema,
    UserReplaceSchema,
    UserUpdateSchema,
)

password_hasher = PasswordHash.recommended()


class UserServiceError(Exception):
    """Базовое исключение сервиса пользователей."""


class UserNotFoundError(UserServiceError):
    """Пользователь не найден."""


class UserAlreadyExistsError(UserServiceError):
    """Пользователь с таким username уже существует."""


class UserConflictError(UserServiceError):
    """Конфликт при изменении или удалении пользователя."""


class InvalidUserDataError(UserServiceError):
    """Некорректные данные пользователя."""


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = UserRepository(session)

    async def _get_user_or_raise(self, user_id: int) -> UserORM:
        user = await self.repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError(f"Пользователь с id {user_id} не найден")
        return user

    async def _ensure_username_available(
        self,
        username: str,
        *,
        exclude_user_id: int | None = None,
    ) -> None:
        existing = await self.repo.get_by_username(username)
        if existing is not None and existing.id != exclude_user_id:
            raise UserAlreadyExistsError(f"Пользователь с именем {username} уже существует")

    @staticmethod
    def _hash_password(password: str) -> str:
        if not password.strip():
            raise InvalidUserDataError("Пароль не может быть пустым")
        return password_hasher.hash(password)

    async def _save_and_read(self, user: UserORM, *, username: str) -> UserReadSchema:
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise UserAlreadyExistsError(
                f"Пользователь с именем {username} уже существует"
            ) from exc

        await self.session.refresh(user)
        return UserReadSchema.model_validate(user)


    async def get_by_id(self, user_id: int) -> UserReadSchema:
        user = await self._get_user_or_raise(user_id)
        return UserReadSchema.model_validate(user)


    async def get_by_username(self, username: str) -> UserReadSchema:
        cleaned = username.strip()
        user = await self.repo.get_by_username(cleaned)
        if user is None:
            raise UserNotFoundError(f"Нет пользователя с именем {cleaned}")
        return UserReadSchema.model_validate(user)


    async def get_all(self, skip: int = 0, limit: int = 100) -> list[UserReadSchema]:
        users = await self.repo.get_all(offset=skip, limit=limit)
        return [UserReadSchema.model_validate(user) for user in users]


    async def create(self, data: UserCreateSchema) -> UserReadSchema:
        await self._ensure_username_available(data.username)
        user = UserORM(
            username=data.username,
            password_hash=self._hash_password(data.password),
        )
        created = await self.repo.create(user)
        return await self._save_and_read(created, username=data.username)


    async def replace(self, user_id: int, data: UserReplaceSchema) -> UserReadSchema:
        user = await self._get_user_or_raise(user_id)
        await self._ensure_username_available(data.username, exclude_user_id=user.id)

        updated = await self.repo.update(
            user,
            {
                "username": data.username,
                "password_hash": self._hash_password(data.password),
            },
        )
        return await self._save_and_read(updated, username=data.username)


    async def update(self, user_id: int, data: UserUpdateSchema) -> UserReadSchema:
        user = await self._get_user_or_raise(user_id)
        payload = data.model_dump(exclude_unset=True)
        if not payload:
            return UserReadSchema.model_validate(user)

        values: dict[str, object] = {}
        target_username = user.username

        if "username" in payload:
            if payload["username"] is None:
                raise InvalidUserDataError("Username не может быть пустым")
            target_username = payload["username"]
            await self._ensure_username_available(target_username, exclude_user_id=user.id)
            values["username"] = target_username

        if "password" in payload:
            if payload["password"] is None:
                raise InvalidUserDataError("Пароль не может быть пустым")
            values["password_hash"] = self._hash_password(payload["password"])

        if not values:
            return UserReadSchema.model_validate(user)

        updated = await self.repo.update(user, values)
        return await self._save_and_read(updated, username=target_username)


    async def delete(self, user_id: int) -> None:
        user = await self._get_user_or_raise(user_id)
        await self.repo.delete(user)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise UserConflictError(
                f"Невозможно удалить пользователя с id {user_id} из-за связанных записей"
            ) from exc
