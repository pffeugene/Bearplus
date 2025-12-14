"""Pytest configuration and fixtures."""
import asyncio
from typing import AsyncGenerator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.database import get_db_session
from app.main import create_app
from app.models import Base


@pytest.fixture
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def test_db_engine():
    """Create test database engine."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture
async def test_db_session(test_db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create test database session."""
    async_session_maker = sessionmaker(
        test_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session_maker() as session:
        yield session


@pytest.fixture
def test_settings():
    """Create test settings."""
    return Settings(
        environment="test",
        debug=True,
        database_url="sqlite+aiosqlite:///:memory:",
        admin_api_key="test-admin-key",
    )


@pytest.fixture
def client(test_settings):
    """Create test client."""
    from fastapi.testclient import TestClient

    app = create_app()
    return TestClient(app)


@pytest.fixture
async def app_with_db(test_db_engine, test_settings):
    """Create app with test database."""

    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async_session_maker = sessionmaker(
            test_db_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        async with async_session_maker() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_get_db

    yield app

    app.dependency_overrides.clear()
