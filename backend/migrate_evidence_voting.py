from sqlalchemy import text
from database import engine


def migrate():
    with engine.begin() as connection:
        connection.execute(text("""
            ALTER TABLE scam_reports
            ADD COLUMN IF NOT EXISTS share_evidence
            BOOLEAN NOT NULL DEFAULT FALSE
        """))

        connection.execute(text("""
            ALTER TABLE verification_votes
            ADD COLUMN IF NOT EXISTS evidence_files
            JSON NOT NULL DEFAULT '[]'::json
        """))

    print("Evidence voting migration completed successfully.")


if __name__ == "__main__":
    migrate()
