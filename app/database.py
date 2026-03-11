from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from .config import get_settings


def create_engine() -> AsyncEngine:
    settings = get_settings()
    url = settings.database_url
    if "+pymysql" in url and "mysql+aiomysql" not in url:
        url = url.replace("+pymysql", "+aiomysql")
    return create_async_engine(url, future=True)


engine = create_engine()
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session():
    async with async_session() as session:
        yield session
