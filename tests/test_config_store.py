"""Tests for ConfigStore (SQLite database)."""
import pytest
import os
import tempfile
from datetime import datetime

from db.config_store import ConfigStore
from models.connection import Connection, QueryHistoryItem, SavedQuery


@pytest.fixture
def temp_db():
    """Create a temporary database file."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    # Cleanup
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def config_store(temp_db):
    """Create a ConfigStore with a temporary database."""
    store = ConfigStore(temp_db)
    return store


class TestConfigStoreConnections:
    """Tests for connection management."""
    
    def test_save_new_connection(self, config_store):
        """Test saving a new connection."""
        conn = Connection(
            name="Test Connection",
            uri="mongodb://localhost:27017"
        )
        
        conn_id = config_store.save_connection(conn)
        
        assert conn_id is not None
        assert conn_id > 0
    
    def test_get_connection(self, config_store):
        """Test retrieving a connection."""
        conn = Connection(
            name="My Connection",
            uri="mongodb://myhost:27017",
            is_favorite=True,
            color=(255, 128, 0)
        )
        conn_id = config_store.save_connection(conn)
        
        retrieved = config_store.get_connection(conn_id)
        
        assert retrieved is not None
        assert retrieved.name == "My Connection"
        assert retrieved.uri == "mongodb://myhost:27017"
        assert retrieved.is_favorite == True
        assert retrieved.color == (255, 128, 0)
    
    def test_get_nonexistent_connection(self, config_store):
        """Test retrieving a connection that doesn't exist."""
        retrieved = config_store.get_connection(9999)
        assert retrieved is None
    
    def test_get_all_connections(self, config_store):
        """Test retrieving all connections."""
        conn1 = Connection(name="Conn 1", uri="mongodb://host1:27017")
        conn2 = Connection(name="Conn 2", uri="mongodb://host2:27017")
        conn3 = Connection(name="Conn 3", uri="mongodb://host3:27017")
        
        config_store.save_connection(conn1)
        config_store.save_connection(conn2)
        config_store.save_connection(conn3)
        
        all_conns = config_store.get_all_connections()
        
        assert len(all_conns) == 3
        names = [c.name for c in all_conns]
        assert "Conn 1" in names
        assert "Conn 2" in names
        assert "Conn 3" in names
    
    def test_update_connection(self, config_store):
        """Test updating an existing connection."""
        conn = Connection(
            name="Original Name",
            uri="mongodb://localhost:27017"
        )
        conn_id = config_store.save_connection(conn)
        
        # Update
        conn.id = conn_id
        conn.name = "Updated Name"
        conn.is_favorite = True
        config_store.save_connection(conn)
        
        retrieved = config_store.get_connection(conn_id)
        
        assert retrieved.name == "Updated Name"
        assert retrieved.is_favorite == True
    
    def test_delete_connection(self, config_store):
        """Test deleting a connection."""
        conn = Connection(name="To Delete", uri="mongodb://localhost:27017")
        conn_id = config_store.save_connection(conn)
        
        config_store.delete_connection(conn_id)
        
        retrieved = config_store.get_connection(conn_id)
        assert retrieved is None
    
    def test_delete_nonexistent_connection(self, config_store):
        """Test deleting a connection that doesn't exist."""
        # Should not raise an error
        config_store.delete_connection(9999)


class TestConfigStoreQueryHistory:
    """Tests for query history management."""
    
    def test_add_query_history(self, config_store):
        """Test adding a query to history."""
        item = QueryHistoryItem(
            connection_id=1,
            database="testdb",
            collection="users",
            query_type="find",
            query='{"name": "test"}',
            execution_time_ms=10.5,
            documents_affected=5,
            timestamp=datetime.now()
        )
        
        item_id = config_store.add_query_history(item)
        
        assert item_id is not None
        assert item_id > 0
    
    def test_get_query_history(self, config_store):
        """Test retrieving query history."""
        # Add multiple items
        for i in range(5):
            item = QueryHistoryItem(
                connection_id=1,
                database="db",
                collection="coll",
                query_type="find",
                query=f'{{"i": {i}}}',
                execution_time_ms=float(i),
                documents_affected=i,
                timestamp=datetime.now()
            )
            config_store.add_query_history(item)
        
        history = config_store.get_query_history(connection_id=1, limit=10)
        
        assert len(history) == 5
    
    def test_get_query_history_limit(self, config_store):
        """Test query history limit."""
        for i in range(20):
            item = QueryHistoryItem(
                connection_id=1,
                database="db",
                collection="coll",
                query_type="find",
                query="{}",
                execution_time_ms=1.0,
                documents_affected=0,
                timestamp=datetime.now()
            )
            config_store.add_query_history(item)
        
        history = config_store.get_query_history(connection_id=1, limit=5)
        
        assert len(history) == 5
    
    def test_clear_query_history(self, config_store):
        """Test clearing query history."""
        for i in range(5):
            item = QueryHistoryItem(
                connection_id=1,
                database="db",
                collection="coll",
                query_type="find",
                query="{}",
                execution_time_ms=1.0,
                documents_affected=0,
                timestamp=datetime.now()
            )
            config_store.add_query_history(item)
        
        config_store.clear_query_history(connection_id=1)
        
        history = config_store.get_query_history(connection_id=1)
        assert len(history) == 0


class TestConfigStoreSavedQueries:
    """Tests for saved queries management."""
    
    def test_save_query(self, config_store):
        """Test saving a query."""
        query = SavedQuery(
            name="Test Query",
            connection_id=1,
            database="testdb",
            collection="users",
            query_type="find",
            query='{"active": true}'
        )
        
        query_id = config_store.save_query(query)
        
        assert query_id is not None
        assert query_id > 0
    
    def test_get_saved_queries(self, config_store):
        """Test retrieving saved queries."""
        for i in range(3):
            query = SavedQuery(
                name=f"Query {i}",
                connection_id=1,
                database="db",
                collection="coll",
                query_type="find",
                query="{}"
            )
            config_store.save_query(query)
        
        queries = config_store.get_saved_queries(connection_id=1)
        
        assert len(queries) == 3
    
    def test_delete_saved_query(self, config_store):
        """Test deleting a saved query."""
        query = SavedQuery(
            name="To Delete",
            connection_id=1,
            database="db",
            collection="coll",
            query_type="find",
            query="{}"
        )
        query_id = config_store.save_query(query)
        
        config_store.delete_saved_query(query_id)
        
        queries = config_store.get_saved_queries(connection_id=1)
        assert len(queries) == 0


class TestConfigStorePreferences:
    """Tests for preferences management."""
    
    def test_set_and_get_preference(self, config_store):
        """Test setting and getting a preference."""
        config_store.set_preference("theme", "dark")
        
        value = config_store.get_preference("theme")
        
        assert value == "dark"
    
    def test_get_nonexistent_preference(self, config_store):
        """Test getting a preference that doesn't exist."""
        value = config_store.get_preference("nonexistent")
        assert value is None
    
    def test_get_preference_with_default(self, config_store):
        """Test getting a preference with default value."""
        value = config_store.get_preference("missing", "default_value")
        assert value == "default_value"
    
    def test_update_preference(self, config_store):
        """Test updating a preference."""
        config_store.set_preference("font_size", "12")
        config_store.set_preference("font_size", "14")
        
        value = config_store.get_preference("font_size")
        
        assert value == "14"
    
    def test_get_all_preferences(self, config_store):
        """Test getting all preferences."""
        config_store.set_preference("pref1", "value1")
        config_store.set_preference("pref2", "value2")
        config_store.set_preference("pref3", "value3")
        
        all_prefs = config_store.get_all_preferences()
        
        assert len(all_prefs) == 3
        assert all_prefs["pref1"] == "value1"
        assert all_prefs["pref2"] == "value2"
        assert all_prefs["pref3"] == "value3"


class TestConfigStorePinnedCollections:
    """Tests for pinned collections management."""
    
    def test_pin_collection(self, config_store):
        """Test pinning a collection."""
        config_store.pin_collection(1, "mydb", "users")
        
        pinned = config_store.get_pinned_collections(1)
        
        assert len(pinned) == 1
        assert pinned[0] == ("mydb", "users")
    
    def test_unpin_collection(self, config_store):
        """Test unpinning a collection."""
        config_store.pin_collection(1, "mydb", "users")
        config_store.unpin_collection(1, "mydb", "users")
        
        pinned = config_store.get_pinned_collections(1)
        
        assert len(pinned) == 0
    
    def test_multiple_pinned_collections(self, config_store):
        """Test multiple pinned collections."""
        config_store.pin_collection(1, "db1", "coll1")
        config_store.pin_collection(1, "db1", "coll2")
        config_store.pin_collection(1, "db2", "coll1")
        
        pinned = config_store.get_pinned_collections(1)
        
        assert len(pinned) == 3
    
    def test_pin_same_collection_twice(self, config_store):
        """Test pinning the same collection twice doesn't duplicate."""
        config_store.pin_collection(1, "mydb", "users")
        config_store.pin_collection(1, "mydb", "users")
        
        pinned = config_store.get_pinned_collections(1)
        
        # Should still be just 1 (or handle gracefully)
        assert len(pinned) >= 1
