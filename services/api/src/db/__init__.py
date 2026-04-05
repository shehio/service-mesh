"""API database package — re-exports engine/session helpers.

The ORM models themselves live in `services/api/src/db/models.py`
(a verbatim duplicate of matchmaker's models — see the drift-warning docstring
inside that file). Matchmaker owns the canonical schema and the Alembic
migration chain (D-07); api imports its own copy here so the package is fully
standalone.
"""
from src.db.engine import create_db_engine, create_session_factory

__all__ = ["create_db_engine", "create_session_factory"]
