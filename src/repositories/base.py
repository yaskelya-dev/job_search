from typing import Any, Generic, Sequence, TypeVar
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    def __init__(self, model: type[ModelType], session: AsyncSession) -> None:
        self.model = model
        self.session = session


    async def create(self, obj: ModelType) -> ModelType:
        self.session.add(obj)
        await self.session.flush()
        return obj


    async def get_by_id(self, obj_id: int) -> ModelType | None:
        stmt = (
            select(self.model)
            .where(self.model.id == obj_id)
            .order_by(self.model.id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


    async def get_all(self, limit: int = 100, offset: int = 0) -> Sequence[ModelType]:
        stmt = (
            select(self.model)
            .order_by(self.model.id)
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()


    async def update(self, obj: ModelType, data: dict[str, Any]) -> ModelType:
        for key, val in data.items():
            if hasattr(obj, key):
                setattr(obj, key, val)

        await self.session.flush()
        return obj


    async def delete(self, obj: ModelType) -> None:
        await self.session.delete(obj)
        await self.session.flush()
