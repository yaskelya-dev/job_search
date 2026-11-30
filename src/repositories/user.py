from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import UserORM
from src.repositories.base import BaseRepository


class UserRepository(BaseRepository[UserORM]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(UserORM, session)

    async def get_by_username(self, username: str) -> UserORM | None:
        stmt = (
            select(self.model)
            .where(self.model.username == username)
            .order_by(self.model.id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
