"""Database engine, sessions and tenant binding.

Every business table carries tenant_id. Isolation is enforced twice:
1. every query filters on tenant_id explicitly, and
2. on PostgreSQL, row-level security policies only show rows whose tenant_id matches
   the transaction setting app.tenant_id, which bind_tenant() sets.
"""

import uuid
from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine, _session_factory
    if _engine is None:
        url = get_settings().database_url
        if url.startswith("sqlite"):
            _engine = create_engine(url, connect_args={"check_same_thread": False})
        else:
            _engine = create_engine(url, pool_pre_ping=True)
        _session_factory = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def new_session() -> Session:
    get_engine()
    assert _session_factory is not None
    return _session_factory()


def reset_engine() -> None:
    """Drop the cached engine (used by tests after changing settings)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def _apply_tenant(connection, tenant_id: uuid.UUID | None) -> None:
    if connection.dialect.name == "postgresql":
        connection.execute(
            text("SELECT set_config('app.tenant_id', :tid, true)"),
            {"tid": str(tenant_id) if tenant_id else ""},
        )


@event.listens_for(Session, "after_begin")
def _set_tenant_on_begin(session: Session, transaction, connection) -> None:
    # Re-apply the tenant at the start of every transaction (set_config is transaction-local).
    _apply_tenant(connection, session.info.get("tenant_id"))


def bind_tenant(session: Session, tenant_id: uuid.UUID) -> None:
    """Scope this session to one tenant, for the current and all later transactions."""
    session.info["tenant_id"] = tenant_id
    if session.in_transaction():
        _apply_tenant(session.connection(), tenant_id)


def get_db() -> Iterator[Session]:
    db = new_session()
    try:
        yield db
    finally:
        db.close()
