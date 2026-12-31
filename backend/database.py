from sqlalchemy import create_engine, URL
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv
import os

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "mysqldb")
DB_USER = os.getenv("DB_USER", "harshini")
DB_PASSWORD = os.environ["DB_PASSWORD"]
DB_NAME = os.getenv("DB_NAME", "academic_db")

DATABASE_URL = URL.create(
    "mysql+pymysql", username=DB_USER, password=DB_PASSWORD, host=DB_HOST, database=DB_NAME
)

engine = create_engine(
    DATABASE_URL, echo=False, hide_parameters=True, pool_pre_ping=True,
    pool_timeout=3, connect_args={"connect_timeout": 3, "read_timeout": 20, "write_timeout": 20},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
