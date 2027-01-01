import sqlite3
from pathlib import Path
from contextlib import contextmanager

# Find the location of this database.py file
BASE_DIR = Path(__file__).resolve().parent

# Create the database file inside the backend folder
DATABASE_PATH = BASE_DIR / "tasks.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection



def initialize_database():
    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                deadline TEXT,
                completed INTEGER NOT NULL DEFAULT 0
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)

        # Check whether the user_id column already exists
        columns = connection.execute(
            "PRAGMA table_info(tasks)"
        ).fetchall()

        column_names = [column["name"] for column in columns]

        # Add user_id only if it doesn't already exist
        if "user_id" not in column_names:
            connection.execute("""
                ALTER TABLE tasks
                ADD COLUMN user_id INTEGER REFERENCES users(id)
            """)

        # Create password reset tokens table
        connection.execute("""
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                used_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_reset_tokens_user
            ON password_reset_tokens(user_id)
        """)

        connection.commit()

    finally:
        connection.close()


@contextmanager
def get_db():
    connection = get_connection()

    try:
        yield connection

    finally:
        connection.close()
