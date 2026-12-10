from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.models import ACTIVE_STATUSES, Base

_ACTIVE_PHONE_INDEX = "uq_wait_tickets_restaurant_active_phone"
_LEGACY_PARTIAL_INDEX = "uq_wait_tickets_active_phone"


def _enable_sqlite_wal(dbapi_conn, _connection_record) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


def make_engine(database_url: str):
    connect_args = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(database_url, connect_args=connect_args, future=True)
    if database_url.startswith("sqlite"):
        event.listen(engine, "connect", _enable_sqlite_wal)
    return engine


def make_session_factory(engine: Engine):
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(bind=engine)
    _ensure_active_phone(engine)


def _ensure_active_phone(engine: Engine) -> None:
    """Add active_phone + UNIQUE (restaurant_id, active_phone) on existing databases.

    create_all already emits this for new SQLite and PostgreSQL databases.
    The statements below match backend/ddl/postgres_active_phone.sql.
    """
    insp = inspect(engine)
    if "wait_tickets" not in insp.get_table_names():
        return
    columns = {col["name"] for col in insp.get_columns("wait_tickets")}
    indexes = {idx["name"] for idx in insp.get_indexes("wait_tickets")}
    statuses = ", ".join(f"'{status}'" for status in ACTIVE_STATUSES)
    with engine.begin() as conn:
        if "active_phone" not in columns:
            conn.execute(text("ALTER TABLE wait_tickets ADD COLUMN active_phone VARCHAR(20)"))
        conn.execute(
            text(
                "UPDATE wait_tickets SET active_phone = phone_e164 "
                f"WHERE status IN ({statuses}) AND active_phone IS NULL"
            )
        )
        if _LEGACY_PARTIAL_INDEX in indexes:
            conn.execute(text(f"DROP INDEX IF EXISTS {_LEGACY_PARTIAL_INDEX}"))
        conn.execute(
            text(
                f"CREATE UNIQUE INDEX IF NOT EXISTS {_ACTIVE_PHONE_INDEX} "
                "ON wait_tickets (restaurant_id, active_phone)"
            )
        )
