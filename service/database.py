import os
from collections.abc import Iterator
from datetime import datetime

from sqlalchemy import URL, CheckConstraint, DateTime, create_engine, delete, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "history"

    __table_args__ = (
        CheckConstraint("probability BETWEEN 0 AND 1", name="ck_history_probability"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    probability: Mapped[float]
    model: Mapped[str | None]


def database_url() -> str | URL:
    if "DATABASE_URL" in os.environ:
        return os.environ["DATABASE_URL"]
    return URL.create(
        "postgresql+psycopg",
        username="loans",
        password=os.environ["POSTGRES_PASSWORD"],
        host="db",
        database="loans",
        query={"connect_timeout": "3", "options": "-c statement_timeout=5000"},
    )


engine = create_engine(database_url(), pool_pre_ping=True, pool_timeout=3)


def get_session() -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as session:
        yield session


def check_history(session: Session) -> None:
    session.execute(select(Record).limit(1))


def save_prediction(session: Session, probability: float, model: str) -> Record:
    record = Record(probability=probability, model=model)
    session.add(record)
    session.commit()
    return record


def get_history(
    session: Session, min_risk: float, max_risk: float, limit: int, offset: int
) -> list[Record]:
    query = (
        select(Record)
        .where(Record.probability.between(min_risk, max_risk))
        .order_by(Record.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(session.scalars(query))


def clear_history(session: Session) -> int:
    result = session.execute(delete(Record))
    session.commit()
    return result.rowcount
