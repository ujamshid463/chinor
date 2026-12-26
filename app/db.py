from datetime import datetime, timezone

from sqlalchemy import BigInteger, DateTime, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.config import cfg


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    premium_until: Mapped[datetime | None] = mapped_column(DateTime)


class Group(Base):
    __tablename__ = "groups"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    title: Mapped[str] = mapped_column(default="")


class Content(Base):
    __tablename__ = "content"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str]  # photo | video
    file_id: Mapped[str]
    caption: Mapped[str] = mapped_column(default="")
    premium: Mapped[bool] = mapped_column(default=False)
    posted: Mapped[bool] = mapped_column(default=False)


class Option(Base):
    __tablename__ = "options"
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str]


engine = create_async_engine(cfg.db_url, pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False)


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def count(model, *where) -> int:
    async with Session() as s:
        return await s.scalar(select(func.count()).select_from(model).where(*where))


async def template() -> str:
    async with Session() as s:
        row = await s.get(Option, "template")
    return row.value if row else "🌳 Chinor"
