
from sqlalchemy import text
from database import engine


def migrate():
    with engine.begin() as connection:
        connection.execute(text("""
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS google_sub VARCHAR(255);
        """))

        connection.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            ix_users_google_sub
            ON users (google_sub);
        """))

    print("Google authentication migration successful.")


if __name__ == "__main__":
    migrate()
