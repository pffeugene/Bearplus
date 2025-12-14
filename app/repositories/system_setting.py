"""System setting repository."""
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SystemSetting
from app.repositories.base import BaseRepository


class SystemSettingRepository(BaseRepository[SystemSetting]):
    """Repository for SystemSetting model."""

    def __init__(self, session: AsyncSession):
        """Initialize system setting repository."""
        super().__init__(session, SystemSetting)

    async def get_by_key(self, key: str) -> Optional[SystemSetting]:
        """Get setting by key."""
        stmt = select(SystemSetting).where(SystemSetting.key == key)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_by_category(self, category: str) -> list[SystemSetting]:
        """Get settings by category."""
        stmt = select(SystemSetting).where(SystemSetting.category == category)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def create_setting(
        self,
        key: str,
        value: str,
        description: Optional[str] = None,
        category: str = "general",
        is_secret: bool = False,
    ) -> SystemSetting:
        """Create a new setting."""
        now = datetime.utcnow()
        setting = SystemSetting(
            key=key,
            value=value,
            description=description,
            category=category,
            is_secret=is_secret,
            created_at=now,
            updated_at=now,
        )
        return await self.create(setting)

    async def update_setting(self, key: str, value: str) -> Optional[SystemSetting]:
        """Update a setting by key."""
        setting = await self.get_by_key(key)
        if not setting:
            return None
        setting.value = value
        setting.updated_at = datetime.utcnow()
        await self.session.commit()
        await self.session.refresh(setting)
        return setting
