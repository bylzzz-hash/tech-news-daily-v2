import os
from sqlalchemy import text
from database import engine

def migrate():
    try:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE reports ADD COLUMN status VARCHAR(255) DEFAULT 'pending'"))
        print("Migration successful: added 'status' column to 'reports' table.")
    except Exception as e:
        print(f"Migration skipped or failed: {e}")

def migrate_review_fields():
    try:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE reports ADD COLUMN llm_review_result VARCHAR(255) DEFAULT NULL"))
        print("Migration successful: added 'llm_review_result' column.")
    except Exception as e:
        print(f"Migration skipped or failed: {e}")
        
    try:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE reports ADD COLUMN llm_review_reason TEXT DEFAULT NULL"))
        print("Migration successful: added 'llm_review_reason' column.")
    except Exception as e:
        print(f"Migration skipped or failed: {e}")

if __name__ == "__main__":
    migrate()
    migrate_review_fields()