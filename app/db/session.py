from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base

from app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
)

AsyncSessionFactory = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

Base = declarative_base()


@asynccontextmanager
async def get_db():
    """Async context manager for database sessions with auto-rollback on error."""
    session = AsyncSessionFactory()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def get_db_session():
    """FastAPI dependency that yields an async DB session."""
    async with get_db() as session:
        yield session


async def create_tables():
    """Create all tables in the database."""
    async with engine.begin() as conn:
        from app.models import user, lesson, payment  # noqa: F401
        await conn.run_sync(Base.metadata.create_all)
