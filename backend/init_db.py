"""Create any missing application tables for local development."""
from app.database import Base, engine
from app import models  # noqa: F401 - registers all ORM models

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    print("Database tables are ready.")
