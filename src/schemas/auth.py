from pydantic import BaseModel, Field

from src.models.user import UserSettings


class LoginSchema(BaseModel):
    username: str = Field(
        min_length=UserSettings.USERNAME_MIN_LENGTH,
        max_length=UserSettings.USERNAME_MAX_LENGTH,
    )
    password: str = Field(
        min_length=UserSettings.PASSWORD_MIN_LENGTH,
        max_length=UserSettings.PASSWORD_MAX_LENGTH,
    )


class LogoutResponseSchema(BaseModel):
    detail: str = "Выход выполнен"
