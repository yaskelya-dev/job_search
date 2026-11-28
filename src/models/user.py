from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from src.models import Base

class UserSettings:
    USERNAME_MIN_LENGTH = 3
    USERNAME_MAX_LENGTH = 50
    PASSWORD_MIN_LENGTH = 3
    PASSWORD_MAX_LENGTH = 50


class UserORM(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(
        String(UserSettings.USERNAME_MAX_LENGTH),
        unique=True,
        index=True,
        nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
