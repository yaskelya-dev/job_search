from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models import Base

if TYPE_CHECKING:
    from src.models.user import UserORM


class PromptSettings:
    TITLE_MIN_LENGTH = 1
    TITLE_MAX_LENGTH = 120
    DESCRIPTION_MIN_LENGTH = 0
    DESCRIPTION_MAX_LENGTH = 500
    CONTENT_MIN_LENGTH = 1


class PromptORM(Base):
    __tablename__ = "prompts"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(PromptSettings.TITLE_MAX_LENGTH), nullable=False)
    description: Mapped[str | None] = mapped_column(String(PromptSettings.DESCRIPTION_MAX_LENGTH), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    user: Mapped["UserORM"] = relationship(back_populates="prompts")
