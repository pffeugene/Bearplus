from typing import Generator
from sqlmodel import Session, SQLModel, create_engine
from metadevdroid.config.settings import settings


engine = create_engine(
    settings.database_url,
    echo=False,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {}
)


def create_db_and_tables():
    """Create all database tables."""
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """Get a database session."""
    with Session(engine) as session:
        yield session


def get_engine():
    """Get the database engine."""
    return engine
