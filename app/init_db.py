from sqlalchemy import inspect, text

from app.database import Base, engine


def _ensure_column(table: str, column: str, ddl: str):
    """create_all não altera tabelas existentes: adiciona colunas novas
    em bancos criados antes de cada recurso (idempotente)."""
    columns = {c["name"] for c in inspect(engine).get_columns(table)}
    if column not in columns:
        with engine.begin() as conn:
            conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN {column} {ddl}'))


def init_db():
    Base.metadata.create_all(bind=engine)
    _ensure_column("groups", "active", "BOOLEAN NOT NULL DEFAULT TRUE")
    _ensure_column("participants", "phone", "VARCHAR")
