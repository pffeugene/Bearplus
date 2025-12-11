"""Initialize database schema and optionally seed data."""
import logging
from metadevdroid.memory.database import create_db_and_tables, get_session
from metadevdroid.memory.services.factory import create_memory_service
from metadevdroid.config.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init_db():
    """Initialize database tables."""
    logger.info("Initializing database...")
    logger.info(f"Database URL: {settings.database_url}")
    
    create_db_and_tables()
    logger.info("Database tables created successfully!")
    
    logger.info(f"Redis enabled: {settings.redis_enabled}")
    logger.info(f"ChromaDB enabled: {settings.chroma_enabled}")


def seed_data():
    """Seed database with sample data."""
    logger.info("Seeding database with sample data...")
    
    session = next(get_session())
    memory_service = create_memory_service(session)
    
    project = memory_service.create_project(
        name="Sample Project",
        description="A sample project for testing"
    )
    logger.info(f"Created project: {project.name} (ID: {project.id})")
    
    requirement = memory_service.create_requirement(
        project_id=project.id,
        title="Sample Requirement",
        description="A sample requirement for testing",
        priority=1
    )
    logger.info(f"Created requirement: {requirement.title} (ID: {requirement.id})")
    
    task = memory_service.create_task(
        project_id=project.id,
        title="Sample Task",
        description="A sample task for testing",
        requirement_id=requirement.id
    )
    logger.info(f"Created task: {task.title} (ID: {task.id})")
    
    logger.info("Database seeded successfully!")


def main():
    """Main entry point."""
    init_db()
    
    try:
        seed_data()
    except Exception as e:
        logger.warning(f"Failed to seed data: {e}")
        logger.info("Database initialized without seed data")


if __name__ == "__main__":
    main()
