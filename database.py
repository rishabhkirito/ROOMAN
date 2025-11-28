import sqlite3
import asyncio
from datetime import datetime

DB_FILE = "call_logs.db"

def init_db():
    """Initializes the database with the call_logs table."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    # Check if table exists to handle migration (simple approach: create new if not exists, 
    # but for this dev cycle I'll just ensure the table has the right columns or recreate it if needed. 
    # Since this is a prototype, I'll stick to CREATE TABLE IF NOT EXISTS but with the new schema. 
    # If the table exists with old schema, it might error on insert. 
    # For simplicity in this context, I will drop and recreate to ensure schema match, 
    # or just add the column if I could, but 'drop' is safer for a clean state in this 'Project' scope.)
    
    # Actually, let's just create it. If it exists, we assume it's compatible or we accept the risk for now.
    # To be safe for the user's previous data, I will ALTER TABLE if it exists, or just create.
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS call_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            model_used TEXT,
            role TEXT,
            content TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Migration hack: check if model_used exists, if not add it
    cursor.execute("PRAGMA table_info(call_logs)")
    columns = [info[1] for info in cursor.fetchall()]
    if "model_used" not in columns:
        cursor.execute("ALTER TABLE call_logs ADD COLUMN model_used TEXT")
        
    conn.commit()
    conn.close()

async def log_entry(session_id, model_used, role, content):
    """Logs a chat entry to the database asynchronously."""
    await asyncio.to_thread(_log_entry_sync, session_id, model_used, role, content)

def _log_entry_sync(session_id, model_used, role, content):
    """Synchronous helper for logging."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO call_logs (session_id, model_used, role, content)
        VALUES (?, ?, ?, ?)
    """, (session_id, model_used, role, content))
    conn.commit()
    conn.close()

# Initialize on module load
init_db()
