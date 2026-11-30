from typing import Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.resume import ResumeORM
from src.repositories.base import BaseRepository


class ResumeRepository(BaseRepository[ResumeORM]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(ResumeORM, session)


    async def get_by_title(self, title: str) -> Sequence[ResumeORM]:
        stmt = (
            select(self.model)
            .where(self.model.title.ilike(f"%{title}%"))
            .order_by(self.model.id)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()


    async def get_by_user_id(
        self, user_id: int, limit: int = 100, offset: int = 0
    ) -> Sequence[ResumeORM]:
        stmt = (
            select(self.model)
            .where(self.model.user_id == user_id)
            .order_by(self.model.id)
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
