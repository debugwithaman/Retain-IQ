import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Defaults to local SQLite for dev/demo simplicity. Swap to Postgres in
# production by setting DATABASE_URL, e.g.
# postgresql://user:pass@host:5432/retainiq -- no code changes needed
# elsewhere since we use the SQLAlchemy ORM throughout.
DATABASE_URL = os.environ.get(
    "DATABASE_URL", "sqlite:///" + os.path.join(os.path.dirname(__file__), "retainiq.db")
)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
