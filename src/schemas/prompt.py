from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.models.prompt import PromptSettings


def _strip_required_text(value: str, field_name: str, min_length: int) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"Поле {field_name} не может быть пустым или состоять только из пробелов")
    if len(stripped) < min_length:
        raise ValueError(f"Минимальная длина {field_name} после обрезки пробелов: {min_length}")
    return stripped


def _strip_optional_text(
    value: str | None,
    field_name: str,
    min_length: int | None = None,
) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if min_length is not None and len(stripped) < min_length:
        raise ValueError(f"Минимальная длина {field_name} после обрезки пробелов: {min_length}")
    return stripped


class PromptBaseSchema(BaseModel):
    title: str = Field(
        min_length=PromptSettings.TITLE_MIN_LENGTH,
        max_length=PromptSettings.TITLE_MAX_LENGTH,
    )
    description: str | None = Field(
        default=None,
        min_length=PromptSettings.DESCRIPTION_MIN_LENGTH,
        max_length=PromptSettings.DESCRIPTION_MAX_LENGTH,
    )
    content: str = Field(min_length=PromptSettings.CONTENT_MIN_LENGTH)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _strip_required_text(value, "title", PromptSettings.TITLE_MIN_LENGTH)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        return _strip_optional_text(
            value, "description", PromptSettings.DESCRIPTION_MIN_LENGTH
        )

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        return _strip_required_text(value, "content", PromptSettings.CONTENT_MIN_LENGTH)


# Для полного обновления (PUT)
class PromptReplaceSchema(PromptBaseSchema):
    pass


class PromptCreateSchema(PromptReplaceSchema):
    pass


# Для частичного обновления (PATCH)
class PromptUpdateSchema(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=PromptSettings.TITLE_MIN_LENGTH,
        max_length=PromptSettings.TITLE_MAX_LENGTH,
    )
    description: str | None = Field(
        default=None,
        min_length=PromptSettings.DESCRIPTION_MIN_LENGTH,
        max_length=PromptSettings.DESCRIPTION_MAX_LENGTH,
    )
    content: str | None = Field(
        default=None,
        min_length=PromptSettings.CONTENT_MIN_LENGTH,
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required_text(value, "title", PromptSettings.TITLE_MIN_LENGTH)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        return _strip_optional_text(
            value, "description", PromptSettings.DESCRIPTION_MIN_LENGTH
        )

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required_text(value, "content", PromptSettings.CONTENT_MIN_LENGTH)


class PromptReadSchema(PromptBaseSchema):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
