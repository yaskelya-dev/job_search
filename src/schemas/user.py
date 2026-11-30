from pydantic import BaseModel, ConfigDict, Field, field_validator
from src.models.user import UserSettings


def _validate_non_blank(value: str | None, field_label: str) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"Поле {field_label} не может быть пустым или состоять только из пробелов")
    return stripped


class UserBaseSchema(BaseModel):
    username: str = Field(
        min_length=UserSettings.USERNAME_MIN_LENGTH,
        max_length=UserSettings.USERNAME_MAX_LENGTH,
    )

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        validated = _validate_non_blank(value, "username")
        assert validated is not None
        if len(validated) < UserSettings.USERNAME_MIN_LENGTH:
            raise ValueError(
                f"Минимальная длина username после обрезки пробелов: {UserSettings.USERNAME_MIN_LENGTH}"
            )
        return validated


class UserReplaceSchema(UserBaseSchema):
    password: str = Field(
        min_length=UserSettings.PASSWORD_MIN_LENGTH,
        max_length=UserSettings.PASSWORD_MAX_LENGTH,
    )

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        validated = _validate_non_blank(value, "password")
        assert validated is not None
        if len(validated) < UserSettings.PASSWORD_MIN_LENGTH:
            raise ValueError(
                f"Минимальная длина password после обрезки пробелов: {UserSettings.PASSWORD_MIN_LENGTH}"
            )
        return validated


class UserCreateSchema(UserReplaceSchema):
    pass


class UserUpdateSchema(BaseModel):
    username: str | None = Field(
        default=None,
        min_length=UserSettings.USERNAME_MIN_LENGTH,
        max_length=UserSettings.USERNAME_MAX_LENGTH,
    )
    password: str | None = Field(
        default=None,
        min_length=UserSettings.PASSWORD_MIN_LENGTH,
        max_length=UserSettings.PASSWORD_MAX_LENGTH,
    )

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str | None) -> str | None:
        validated = _validate_non_blank(value, "username")
        if validated is not None and len(validated) < UserSettings.USERNAME_MIN_LENGTH:
            raise ValueError(
                f"Минимальная длина username после обрезки пробелов: {UserSettings.USERNAME_MIN_LENGTH}"
            )
        return validated

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str | None) -> str | None:
        validated = _validate_non_blank(value, "password")
        if validated is not None and len(validated) < UserSettings.PASSWORD_MIN_LENGTH:
            raise ValueError(
                f"Минимальная длина password после обрезки пробелов: {UserSettings.PASSWORD_MIN_LENGTH}"
            )
        return validated


class UserReadSchema(UserBaseSchema):
    model_config = ConfigDict(from_attributes=True)
    id: int
