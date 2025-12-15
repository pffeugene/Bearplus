"""Settings management routes."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.errors import ConflictError, ResourceNotFoundError
from app.logging import get_logger
from app.repositories.system_setting import SystemSettingRepository
from app.schemas import SystemSettingCreate, SystemSettingResponse, SystemSettingUpdate
from app.security import verify_admin_key

logger = get_logger(__name__)
router = APIRouter(prefix="/settings", tags=["settings"])


@router.post(
    "",
    response_model=SystemSettingResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_admin_key)],
)
async def create_setting(
    setting: SystemSettingCreate,
    session: AsyncSession = Depends(get_db_session),
):
    """Create a new setting.

    Args:
        setting: Setting creation data
        session: Database session

    Returns:
        Created setting

    Raises:
        ConflictError: If setting key already exists
    """
    repo = SystemSettingRepository(session)
    existing = await repo.get_by_key(setting.key)
    if existing:
        raise ConflictError(f"Setting with key '{setting.key}' already exists")

    created = await repo.create_setting(
        key=setting.key,
        value=setting.value,
        description=setting.description,
        category=setting.category,
        is_secret=setting.is_secret,
    )
    logger.info(f"Setting created: {created.key}")
    return created


@router.get(
    "",
    response_model=list[SystemSettingResponse],
    dependencies=[Depends(verify_admin_key)],
)
async def list_settings(
    category: str = None,
    skip: int = 0,
    limit: int = 100,
    session: AsyncSession = Depends(get_db_session),
):
    """List settings.

    Args:
        category: Filter by category
        skip: Number of records to skip
        limit: Maximum records to return
        session: Database session

    Returns:
        List of settings
    """
    repo = SystemSettingRepository(session)

    if category:
        settings = await repo.get_by_category(category)
    else:
        settings = await repo.get_all(skip=skip, limit=limit)

    return settings[skip : skip + limit]


@router.get(
    "/{setting_id}",
    response_model=SystemSettingResponse,
    dependencies=[Depends(verify_admin_key)],
)
async def get_setting(
    setting_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    """Get setting details.

    Args:
        setting_id: Setting ID
        session: Database session

    Returns:
        Setting details

    Raises:
        ResourceNotFoundError: If setting not found
    """
    repo = SystemSettingRepository(session)
    setting = await repo.get_by_id(setting_id)
    if not setting:
        raise ResourceNotFoundError("SystemSetting", setting_id)
    return setting


@router.put(
    "/{setting_id}",
    response_model=SystemSettingResponse,
    dependencies=[Depends(verify_admin_key)],
)
async def update_setting(
    setting_id: int,
    update_data: SystemSettingUpdate,
    session: AsyncSession = Depends(get_db_session),
):
    """Update setting.

    Args:
        setting_id: Setting ID
        update_data: Update data
        session: Database session

    Returns:
        Updated setting

    Raises:
        ResourceNotFoundError: If setting not found
    """
    repo = SystemSettingRepository(session)
    update_dict = update_data.model_dump(exclude_unset=True)
    setting = await repo.update(setting_id, **update_dict)
    if not setting:
        raise ResourceNotFoundError("SystemSetting", setting_id)
    logger.info(f"Setting updated: {setting.key}")
    return setting


@router.delete(
    "/{setting_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_admin_key)],
)
async def delete_setting(
    setting_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    """Delete setting.

    Args:
        setting_id: Setting ID
        session: Database session

    Raises:
        ResourceNotFoundError: If setting not found
    """
    repo = SystemSettingRepository(session)
    deleted = await repo.delete(setting_id)
    if not deleted:
        raise ResourceNotFoundError("SystemSetting", setting_id)
    logger.info(f"Setting deleted: {setting_id}")
