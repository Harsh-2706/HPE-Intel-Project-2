import sqlite3
import bcrypt
from datetime import datetime
from contextlib import contextmanager
import pandas as pd

DB_PATH = "users.db"

@contextmanager
def get_db_connection():
    """Context manager for database connections"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def init_database():
    """Initialize database with auto-migration"""
    with get_db_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                email TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL,
                current_stock INTEGER DEFAULT 0,
                reorder_point REAL DEFAULT 0,
                safety_stock REAL DEFAULT 0,
                eoq REAL DEFAULT 0,
                lead_time INTEGER DEFAULT 7,
                service_level REAL DEFAULT 0.95,
                user_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS demand_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                date DATE NOT NULL,
                demand INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES products(id),
                UNIQUE(product_id, date)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_token TEXT UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS low_stock_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                alert_sent BOOLEAN DEFAULT 0,
                sent_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES products(id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        try:
            cursor.execute("ALTER TABLE products ADD COLUMN min_stock INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass
        try:
            cursor.execute("ALTER TABLE products ADD COLUMN max_stock INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))

def create_user(username: str, password: str, email: str = None) -> bool:
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (username, password_hash, email) VALUES (?, ?, ?)",
                (username, hash_password(password), email)
            )
            return True
    except sqlite3.IntegrityError:
        return False

def authenticate_user(username: str, password: str) -> dict:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, username, email, password_hash FROM users WHERE username = ?",
            (username,)
        )
        user = cursor.fetchone()
        if user and verify_password(password, user['password_hash']):
            return {'id': user['id'], 'username': user['username'], 'email': user['email']}
        return None

def save_product(user_id: int, product_name: str, current_stock: int = 0,
                 reorder_point: float = 0, safety_stock: float = 0,
                 eoq: float = 0, lead_time: int = 7, service_level: float = 0.95):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM products WHERE product_name = ? AND user_id = ?",
            (product_name, user_id)
        )
        existing = cursor.fetchone()
        if existing:
            cursor.execute("""
                UPDATE products
                SET current_stock = ?, reorder_point = ?, safety_stock = ?,
                    eoq = ?, lead_time = ?, service_level = ?, updated_at = ?
                WHERE id = ?
            """, (current_stock, reorder_point, safety_stock, eoq, lead_time,
                  service_level, datetime.now(), existing['id']))
            return existing['id']
        else:
            cursor.execute("""
                INSERT INTO products
                (product_name, current_stock, reorder_point, safety_stock, eoq,
                 lead_time, service_level, user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (product_name, current_stock, reorder_point, safety_stock,
                  eoq, lead_time, service_level, user_id))
            return cursor.lastrowid

def get_user_products(user_id: int) -> pd.DataFrame:
    with get_db_connection() as conn:
        return pd.read_sql_query(
            "SELECT * FROM products WHERE user_id = ? ORDER BY updated_at DESC",
            conn, params=(user_id,)
        )

def save_demand_history(product_id: int, date: str, demand: int):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO demand_history (product_id, date, demand)
            VALUES (?, ?, ?)
        """, (product_id, date, demand))

def get_demand_history(product_id: int) -> pd.DataFrame:
    with get_db_connection() as conn:
        df = pd.read_sql_query(
            "SELECT date, demand FROM demand_history WHERE product_id = ? ORDER BY date ASC",
            conn, params=(product_id,)
        )
        if not df.empty:
            df['date'] = pd.to_datetime(df['date'])
        return df

def check_low_stock(user_id: int) -> pd.DataFrame:
    with get_db_connection() as conn:
        return pd.read_sql_query("""
            SELECT id, product_name, current_stock, reorder_point
            FROM products WHERE user_id = ? AND current_stock <= reorder_point
        """, conn, params=(user_id,))

def create_session(user_id: int, session_token: str, expires_in_hours: int = 24):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        expires_at = datetime.now().timestamp() + (expires_in_hours * 3600)
        cursor.execute("""
            INSERT INTO sessions (user_id, session_token, expires_at)
            VALUES (?, ?, datetime(?, 'unixepoch'))
        """, (user_id, session_token, expires_at))

def get_session(session_token: str) -> dict:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT s.user_id, u.username, u.email
            FROM sessions s JOIN users u ON s.user_id = u.id
            WHERE s.session_token = ? AND s.expires_at > datetime('now')
        """, (session_token,))
        session = cursor.fetchone()
        return dict(session) if session else None

def delete_session(session_token: str):
    with get_db_connection() as conn:
        conn.cursor().execute("DELETE FROM sessions WHERE session_token = ?", (session_token,))
