from collections.abc import Iterator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def configure(engine: Engine) -> None:
    """Point the app at an engine (used by tests to swap in SQLite)."""
    global _engine, _SessionLocal
    _engine = engine
    _SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_engine() -> Engine:
    if _engine is None:
        # hide_parameters: a failed query must not put names and contacts in the log.
        configure(create_engine(get_settings().database_url, pool_pre_ping=True, hide_parameters=True))
    assert _engine is not None
    return _engine


def session_factory() -> sessionmaker[Session]:
    get_engine()
    assert _SessionLocal is not None
    return _SessionLocal


def get_db() -> Iterator[Session]:
    db = session_factory()()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app import models  # noqa: F401  (registers tables)

    engine = get_engine()
    Base.metadata.create_all(engine)
    _add_class_capacity(engine)


# Used once, for databases made before classes had a capacity.
STARTER_CLASS_CAPACITY = 20


def _add_class_capacity(engine: Engine) -> None:
    """create_all never changes an existing table, so add the column to older databases here."""
    if "capacity" in {c["name"] for c in inspect(engine).get_columns("classes")}:
        return
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE classes ADD COLUMN capacity INTEGER"))
        # Classes with a store page are registered there; the studio's own ones get a starting capacity.
        conn.execute(text("UPDATE classes SET capacity = :n WHERE product_url = ''"), {"n": STARTER_CLASS_CAPACITY})
