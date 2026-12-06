from sqlalchemy import inspect, text

from app.database import Base, engine


def init_db():
    Base.metadata.create_all(bind=engine)

    # create_all não altera tabelas existentes: adiciona a coluna "active"
    # em bancos criados antes do recurso de desativar grupos.
    columns = {c["name"] for c in inspect(engine).get_columns("groups")}
    if "active" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text('ALTER TABLE "groups" ADD COLUMN active BOOLEAN NOT NULL DEFAULT TRUE')
            )
