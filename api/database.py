from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from tinydb import TinyDB
from pathlib import Path

# SQLite setup for relational data
SQLITE_DATABASE_URL = "sqlite:///./ct200.db"
engine = create_engine(
    SQLITE_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# TinyDB setup for NoSQL store (LLM outputs)
DB_PATH = Path("./data")
DB_PATH.mkdir(exist_ok=True)
nosql_db = TinyDB(DB_PATH / 'nosql_store.json')
test_cases_table = nosql_db.table('test_cases')

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
