"""SQLite configuration store for MongoDB Explorer."""
import sqlite3
import json
from pathlib import Path
from typing import Optional
from datetime import datetime
from contextlib import contextmanager

from models.connection import Connection, QueryHistoryItem, SavedQuery


class ConfigStore:
    """SQLite-based configuration and data store."""
    
    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            # Default to user's config directory
            config_dir = Path.home() / ".mongo-explorer"
            config_dir.mkdir(exist_ok=True)
            db_path = str(config_dir / "config.db")
        
        self.db_path = db_path
        self._init_db()
    
    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def _init_db(self):
        """Initialize database schema."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Connections table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS connections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    uri TEXT NOT NULL,
                    color TEXT NOT NULL DEFAULT '[0, 237, 100]',
                    ssh_config TEXT DEFAULT '{}',
                    tls_config TEXT DEFAULT '{}',
                    last_used TEXT,
                    is_favorite INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Query history table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS query_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    connection_id INTEGER,
                    database TEXT,
                    collection TEXT,
                    query_type TEXT DEFAULT 'find',
                    query TEXT NOT NULL,
                    execution_time_ms REAL DEFAULT 0,
                    documents_affected INTEGER DEFAULT 0,
                    timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (connection_id) REFERENCES connections(id) ON DELETE CASCADE
                )
            """)
            
            # Saved queries table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS saved_queries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    connection_id INTEGER,
                    database TEXT,
                    collection TEXT,
                    query_type TEXT DEFAULT 'find',
                    query TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (connection_id) REFERENCES connections(id) ON DELETE SET NULL
                )
            """)
            
            # Preferences table (key-value store)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS preferences (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)
            
            # Pinned collections table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS pinned_collections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    connection_id INTEGER NOT NULL,
                    database TEXT NOT NULL,
                    collection TEXT NOT NULL,
                    pinned_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (connection_id) REFERENCES connections(id) ON DELETE CASCADE,
                    UNIQUE(connection_id, database, collection)
                )
            """)
            
            # Create indexes for performance
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_query_history_connection ON query_history(connection_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_query_history_timestamp ON query_history(timestamp DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_saved_queries_connection ON saved_queries(connection_id)")
    
    # ==================== Connection Methods ====================
    
    def save_connection(self, connection: Connection) -> int:
        """Save or update a connection. Returns the connection ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            if connection.id is None:
                # Insert new connection
                cursor.execute("""
                    INSERT INTO connections (name, uri, color, ssh_config, tls_config, is_favorite)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    connection.name,
                    connection.uri,
                    json.dumps(list(connection.color)),
                    json.dumps(connection.ssh_config.to_dict()),
                    json.dumps(connection.tls_config.to_dict()),
                    1 if connection.is_favorite else 0,
                ))
                return cursor.lastrowid
            else:
                # Update existing connection
                cursor.execute("""
                    UPDATE connections
                    SET name = ?, uri = ?, color = ?, ssh_config = ?, tls_config = ?, is_favorite = ?
                    WHERE id = ?
                """, (
                    connection.name,
                    connection.uri,
                    json.dumps(list(connection.color)),
                    json.dumps(connection.ssh_config.to_dict()),
                    json.dumps(connection.tls_config.to_dict()),
                    1 if connection.is_favorite else 0,
                    connection.id,
                ))
                return connection.id
    
    def get_connection(self, connection_id: int) -> Optional[Connection]:
        """Get a connection by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM connections WHERE id = ?", (connection_id,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_connection(row)
            return None
    
    def get_all_connections(self) -> list[Connection]:
        """Get all saved connections."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM connections ORDER BY is_favorite DESC, last_used DESC, name ASC")
            return [self._row_to_connection(row) for row in cursor.fetchall()]
    
    def delete_connection(self, connection_id: int) -> bool:
        """Delete a connection."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM connections WHERE id = ?", (connection_id,))
            return cursor.rowcount > 0
    
    def update_connection_last_used(self, connection_id: int):
        """Update the last_used timestamp for a connection."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE connections SET last_used = ? WHERE id = ?",
                (datetime.now().isoformat(), connection_id)
            )
    
    def _row_to_connection(self, row: sqlite3.Row) -> Connection:
        """Convert a database row to a Connection object."""
        from models.connection import SSHConfig, TLSConfig
        
        return Connection(
            id=row["id"],
            name=row["name"],
            uri=row["uri"],
            color=tuple(json.loads(row["color"])),
            ssh_config=SSHConfig.from_dict(json.loads(row["ssh_config"] or "{}")),
            tls_config=TLSConfig.from_dict(json.loads(row["tls_config"] or "{}")),
            last_used=datetime.fromisoformat(row["last_used"]) if row["last_used"] else None,
            is_favorite=bool(row["is_favorite"]),
        )
    
    # ==================== Query History Methods ====================
    
    def add_query_history(self, item: QueryHistoryItem) -> int:
        """Add a query to history."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO query_history 
                (connection_id, database, collection, query_type, query, execution_time_ms, documents_affected, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item.connection_id,
                item.database,
                item.collection,
                item.query_type,
                item.query,
                item.execution_time_ms,
                item.documents_affected,
                item.timestamp.isoformat(),
            ))
            return cursor.lastrowid
    
    def get_query_history(self, connection_id: Optional[int] = None, limit: int = 100) -> list[QueryHistoryItem]:
        """Get query history, optionally filtered by connection."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            if connection_id:
                cursor.execute(
                    "SELECT * FROM query_history WHERE connection_id = ? ORDER BY timestamp DESC LIMIT ?",
                    (connection_id, limit)
                )
            else:
                cursor.execute(
                    "SELECT * FROM query_history ORDER BY timestamp DESC LIMIT ?",
                    (limit,)
                )
            
            return [self._row_to_query_history(row) for row in cursor.fetchall()]
    
    def clear_query_history(self, connection_id: Optional[int] = None):
        """Clear query history."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if connection_id:
                cursor.execute("DELETE FROM query_history WHERE connection_id = ?", (connection_id,))
            else:
                cursor.execute("DELETE FROM query_history")
    
    def _row_to_query_history(self, row: sqlite3.Row) -> QueryHistoryItem:
        """Convert a database row to a QueryHistoryItem."""
        return QueryHistoryItem(
            id=row["id"],
            connection_id=row["connection_id"],
            database=row["database"],
            collection=row["collection"],
            query_type=row["query_type"],
            query=row["query"],
            execution_time_ms=row["execution_time_ms"],
            documents_affected=row["documents_affected"],
            timestamp=datetime.fromisoformat(row["timestamp"]) if row["timestamp"] else datetime.now(),
        )
    
    # ==================== Saved Queries Methods ====================
    
    def save_query(self, query: SavedQuery) -> int:
        """Save a query."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            if query.id is None:
                cursor.execute("""
                    INSERT INTO saved_queries 
                    (name, description, connection_id, database, collection, query_type, query)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    query.name,
                    query.description,
                    query.connection_id,
                    query.database,
                    query.collection,
                    query.query_type,
                    query.query,
                ))
                return cursor.lastrowid
            else:
                cursor.execute("""
                    UPDATE saved_queries
                    SET name = ?, description = ?, connection_id = ?, database = ?, 
                        collection = ?, query_type = ?, query = ?
                    WHERE id = ?
                """, (
                    query.name,
                    query.description,
                    query.connection_id,
                    query.database,
                    query.collection,
                    query.query_type,
                    query.query,
                    query.id,
                ))
                return query.id
    
    def get_saved_queries(self, connection_id: Optional[int] = None) -> list[SavedQuery]:
        """Get saved queries, optionally filtered by connection."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            if connection_id:
                cursor.execute(
                    "SELECT * FROM saved_queries WHERE connection_id = ? OR connection_id IS NULL ORDER BY name",
                    (connection_id,)
                )
            else:
                cursor.execute("SELECT * FROM saved_queries ORDER BY name")
            
            return [self._row_to_saved_query(row) for row in cursor.fetchall()]
    
    def delete_saved_query(self, query_id: int) -> bool:
        """Delete a saved query."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM saved_queries WHERE id = ?", (query_id,))
            return cursor.rowcount > 0
    
    def _row_to_saved_query(self, row: sqlite3.Row) -> SavedQuery:
        """Convert a database row to a SavedQuery."""
        return SavedQuery(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            connection_id=row["connection_id"],
            database=row["database"],
            collection=row["collection"],
            query_type=row["query_type"],
            query=row["query"],
            created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else datetime.now(),
        )
    
    # ==================== Preferences Methods ====================
    
    def set_preference(self, key: str, value: any):
        """Set a preference value."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO preferences (key, value) VALUES (?, ?)",
                (key, json.dumps(value))
            )
    
    def get_preference(self, key: str, default: any = None) -> any:
        """Get a preference value."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM preferences WHERE key = ?", (key,))
            row = cursor.fetchone()
            
            if row:
                return json.loads(row["value"])
            return default
    
    def get_all_preferences(self) -> dict:
        """Get all preferences as a dictionary."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT key, value FROM preferences")
            return {row["key"]: json.loads(row["value"]) for row in cursor.fetchall()}
    
    # ==================== Pinned Collections Methods ====================
    
    def pin_collection(self, connection_id: int, database: str, collection: str):
        """Pin a collection."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO pinned_collections (connection_id, database, collection)
                VALUES (?, ?, ?)
            """, (connection_id, database, collection))
    
    def unpin_collection(self, connection_id: int, database: str, collection: str):
        """Unpin a collection."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                DELETE FROM pinned_collections 
                WHERE connection_id = ? AND database = ? AND collection = ?
            """, (connection_id, database, collection))
    
    def get_pinned_collections(self, connection_id: int) -> list[tuple[str, str]]:
        """Get pinned collections for a connection."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT database, collection FROM pinned_collections WHERE connection_id = ? ORDER BY pinned_at",
                (connection_id,)
            )
            return [(row["database"], row["collection"]) for row in cursor.fetchall()]
    
    def is_collection_pinned(self, connection_id: int, database: str, collection: str) -> bool:
        """Check if a collection is pinned."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 1 FROM pinned_collections 
                WHERE connection_id = ? AND database = ? AND collection = ?
            """, (connection_id, database, collection))
            return cursor.fetchone() is not None


# Global instance
_config_store: Optional[ConfigStore] = None


def get_config_store() -> ConfigStore:
    """Get the global config store instance."""
    global _config_store
    if _config_store is None:
        _config_store = ConfigStore()
    return _config_store
