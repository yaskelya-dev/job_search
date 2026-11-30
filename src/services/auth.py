from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.repositories.user import UserRepository
from src.schemas.auth import LoginSchema
from src.schemas.user import UserReadSchema
from src.services.user import password_hasher

# Предвычисленный фиктивный хэш для выравнивания времени ответа при несуществующем пользователе
_DUMMY_PASSWORD_HASH = password_hasher.hash("invalid-user-dummy-password")


class AuthError(Exception):
    """Базовое исключение сервиса аутентификации."""


class InvalidCredentialsError(AuthError):
    """Неверный логин или пароль."""


class UnauthorizedError(AuthError):
    """Токен отсутствует, подделан или просрочен."""


class AuthService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        secret_key: str = settings.AUTH.AUTH_SECRET_KEY,
        salt: str = settings.AUTH.SALT,
        max_age_seconds: int = settings.AUTH.COOKIE_MAX_AGE_SECONDS,
    ) -> None:
        if not secret_key or secret_key == "CHANGE_ME_TO_A_LONG_RANDOM_SECRET_KEY":
            raise ValueError("Не задан надёжный secret_key для AuthService")

        self.session = session
        self.user_repo = UserRepository(session)
        self.max_age_seconds = max_age_seconds
        self.serializer = URLSafeTimedSerializer(secret_key=secret_key, salt=salt)

    def _create_session_token(self, user_id: int) -> str:
        return self.serializer.dumps({"user_id": user_id})

    def _extract_user_id(self, token: str | None) -> int:
        if not token or not token.strip():
            raise UnauthorizedError("Требуется аутентификация")

        try:
            payload = self.serializer.loads(token, max_age=self.max_age_seconds)
        except SignatureExpired as exc:
            raise UnauthorizedError("Срок действия сессии истёк") from exc
        except BadSignature as exc:
            raise UnauthorizedError("Недействительная подпись сессии") from exc

        if not isinstance(payload, dict):
            raise UnauthorizedError("Некорректный формат данных сессии")

        user_id = payload.get("user_id")
        if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
            raise UnauthorizedError("Некорректные данные сессии")

        return user_id

    async def login(self, data: LoginSchema) -> tuple[str, UserReadSchema]:
        normalized_username = data.username.strip()
        user = await self.user_repo.get_by_username(normalized_username)

        hash_to_verify = user.password_hash if user is not None else _DUMMY_PASSWORD_HASH
        is_valid_password = password_hasher.verify(data.password, hash_to_verify)

        if user is None or not is_valid_password:
            raise InvalidCredentialsError("Неверный username или пароль")

        token = self._create_session_token(user.id)
        return token, UserReadSchema.model_validate(user)

    async def get_current_user(self, token: str | None) -> UserReadSchema:
        user_id = self._extract_user_id(token)
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise UnauthorizedError("Пользователь не найден")
        return UserReadSchema.model_validate(user)
