"""Run Christmasly's versioned PostgreSQL schema migrations and theme seeding."""
from app.config import Config
from app import db


def main() -> None:
    config = Config()
    if not config.database_url.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        raise SystemExit("Refusing to migrate: set DATABASE_URL to the Neon PostgreSQL connection string.")
    engine = db.make_engine(config.database_url)
    try:
        db.migrate(engine)
    finally:
        engine.dispose()
    print("Christmasly migrations completed successfully.")


if __name__ == "__main__":
    main()
