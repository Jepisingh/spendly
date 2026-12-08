"""Database module for expense tracker."""
import sqlite3
from pathlib import Path

DATABASE_PATH = Path(__file__).parent / "expenses.db"


def get_db():
    """Returns a SQLite connection with row_factory and foreign keys enabled."""
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Creates all tables using CREATE TABLE IF NOT EXISTS."""
    conn = get_db()
    cursor = conn.cursor()

    # Create users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Create categories table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            icon TEXT
        )
    """)

    # Create expenses table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            description TEXT,
            date DATE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories (id)
        )
    """)

    conn.commit()
    conn.close()


def seed_db():
    """Inserts sample data for development."""
    conn = get_db()
    cursor = conn.cursor()

    # Insert sample users
    cursor.execute("""
        INSERT OR IGNORE INTO users (id, name, email, password_hash)
        VALUES (1, 'Test User', 'test@example.com', 'hashedpassword')
    """)

    # Insert default categories
    categories = [
        ('Food', '🍽️'),
        ('Bills', '💡'),
        ('Transport', '🚗'),
        ('Health', '💊'),
        ('Entertainment', '🎉'),
        ('Shopping', '🛍️'),
        ('Other', '📦'),
    ]

    for name, icon in categories:
        cursor.execute("""
            INSERT OR IGNORE INTO categories (name, icon)
            VALUES (?, ?)
        """, (name, icon))

    # Insert sample expenses
    sample_expenses = [
        (1, 1, 4500.00, 'Electricity bill', '2026-03-01'),
        (1, 1, 1200.00, 'Groceries', '2026-03-05'),
        (1, 2, 800.00, 'Bus fare', '2026-03-08'),
        (1, 3, 1500.00, 'Doctor visit', '2026-03-10'),
        (1, 1, 2000.00, 'Netflix subscription', '2026-03-12'),
        (1, 4, 3500.00, 'Rent', '2026-03-15'),
        (1, 1, 2500.00, 'Restaurant dinner', '2026-03-18'),
        (1, 5, 1000.00, 'Movie tickets', '2026-03-20'),
    ]

    for user_id, cat_id, amount, desc, date in sample_expenses:
        cursor.execute("""
            INSERT OR IGNORE INTO expenses (user_id, category_id, amount, description, date)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, cat_id, amount, desc, date))

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    seed_db()
    print("Database initialized and seeded!")