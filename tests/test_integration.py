"""Integration tests for MongoDB Explorer."""
import pytest
import tempfile
import os
from datetime import datetime


class TestIntegrationConfigStore:
    """Integration tests for config store with models."""
    
    @pytest.fixture
    def temp_db(self):
        """Create a temporary database file."""
        fd, path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        yield path
        if os.path.exists(path):
            os.unlink(path)
    
    @pytest.fixture
    def config_store(self, temp_db):
        """Create a ConfigStore with temporary database."""
        from db.config_store import ConfigStore
        return ConfigStore(temp_db)
    
    def test_connection_save_and_load_roundtrip(self, config_store):
        """Test saving and loading a connection preserves all data."""
        from models.connection import Connection, SSHConfig, TLSConfig
        
        # Create a complex connection
        original = Connection(
            name="Production Server",
            uri="mongodb://admin:secret@prod.example.com:27017/mydb?ssl=true",
            color=(255, 100, 50),
            is_favorite=True,
            ssh_config=SSHConfig(
                enabled=True,
                host="bastion.example.com",
                port=22,
                username="sshuser",
                private_key_path="/home/user/.ssh/id_rsa"
            ),
            tls_config=TLSConfig(
                enabled=True,
                ca_file="/certs/ca.pem",
                allow_invalid_certificates=False
            )
        )
        
        # Save
        saved_id = config_store.save_connection(original)
        assert saved_id is not None
        
        # Load
        loaded = config_store.get_connection(saved_id)
        assert loaded is not None
        
        # Verify all fields
        assert loaded.name == original.name
        assert loaded.uri == original.uri
        assert loaded.color == original.color
        assert loaded.is_favorite == original.is_favorite
        assert loaded.ssh_config.enabled == original.ssh_config.enabled
        assert loaded.ssh_config.host == original.ssh_config.host
        assert loaded.tls_config.enabled == original.tls_config.enabled
        assert loaded.tls_config.ca_file == original.tls_config.ca_file
    
    def test_query_history_with_connection(self, config_store):
        """Test query history is properly associated with connections."""
        from models.connection import Connection, QueryHistoryItem
        
        # Create connection
        conn = Connection(name="Test", uri="mongodb://localhost:27017")
        conn_id = config_store.save_connection(conn)
        
        # Add query history
        history = QueryHistoryItem(
            connection_id=conn_id,
            database="testdb",
            collection="users",
            query_type="find",
            query='{"status": "active"}',
            execution_time_ms=15.5,
            documents_affected=100
        )
        
        config_store.add_query_history(history)
        
        # Retrieve history
        items = config_store.get_query_history(conn_id)
        
        assert len(items) > 0
        assert items[0].connection_id == conn_id
        assert items[0].database == "testdb"
        assert items[0].collection == "users"
    
    def test_saved_queries_crud(self, config_store):
        """Test CRUD operations for saved queries."""
        from models.connection import SavedQuery
        
        # Create
        query = SavedQuery(
            name="Find Active Users",
            description="Find all users with active status",
            database="mydb",
            collection="users",
            query_type="find",
            query='{"status": "active"}'
        )
        
        query_id = config_store.save_query(query)
        assert query_id is not None
        
        # Read
        queries = config_store.get_saved_queries()
        assert len(queries) > 0
        assert any(q.name == "Find Active Users" for q in queries)
        
        # Delete
        result = config_store.delete_saved_query(query_id)
        assert result == True
        
        # Verify deleted
        queries = config_store.get_saved_queries()
        assert not any(q.id == query_id for q in queries)
    
    def test_preferences_persistence(self, config_store):
        """Test preferences are properly persisted."""
        # Set various preferences
        config_store.set_preference("theme", "dark")
        config_store.set_preference("font_size", "14")
        config_store.set_preference("auto_connect", "true")
        config_store.set_preference("page_size", "50")
        
        # Verify
        assert config_store.get_preference("theme") == "dark"
        assert config_store.get_preference("font_size") == "14"
        assert config_store.get_preference("auto_connect") == "true"
        assert config_store.get_preference("page_size") == "50"
        
        # Get all
        all_prefs = config_store.get_all_preferences()
        assert len(all_prefs) >= 4
    
    def test_pinned_collections_with_connection(self, config_store):
        """Test pinned collections are associated with connections."""
        from models.connection import Connection
        
        # Create connection
        conn = Connection(name="Test", uri="mongodb://localhost:27017")
        conn_id = config_store.save_connection(conn)
        
        # Pin collections
        config_store.pin_collection(conn_id, "mydb", "users")
        config_store.pin_collection(conn_id, "mydb", "orders")
        config_store.pin_collection(conn_id, "analytics", "events")
        
        # Verify
        pinned = config_store.get_pinned_collections(conn_id)
        assert len(pinned) == 3
        
        # Unpin one
        config_store.unpin_collection(conn_id, "mydb", "orders")
        pinned = config_store.get_pinned_collections(conn_id)
        assert len(pinned) == 2


class TestIntegrationJsonHelpers:
    """Integration tests for JSON helpers with BSON types."""
    
    def test_complex_document_roundtrip(self):
        """Test converting complex documents to JSON and back."""
        from bson import ObjectId
        from datetime import datetime
        from utils.json_helpers import doc_to_json, json_to_doc
        
        original = {
            "_id": ObjectId(),
            "name": "Test User",
            "age": 30,
            "active": True,
            "balance": 1234.56,
            "tags": ["developer", "admin"],
            "profile": {
                "bio": "Hello world",
                "website": None
            },
            "created_at": datetime(2024, 1, 15, 10, 30, 0)
        }
        
        # Convert to JSON
        json_str = doc_to_json(original)
        
        # Parse back
        parsed = json_to_doc(json_str)
        
        # Verify structure
        assert "name" in parsed
        assert parsed["name"] == "Test User"
        assert parsed["age"] == 30
        assert parsed["active"] == True
        assert "tags" in parsed
        assert len(parsed["tags"]) == 2
    
    def test_mongodb_extended_json(self):
        """Test MongoDB extended JSON format."""
        from utils.json_helpers import json_to_doc
        
        # Extended JSON with ObjectId
        json_str = '{"_id": {"$oid": "507f1f77bcf86cd799439011"}, "name": "Test"}'
        doc = json_to_doc(json_str)
        
        assert "name" in doc
        assert doc["name"] == "Test"


class TestIntegrationMongoClient:
    """Integration tests for MongoDB client (mocked)."""
    
    def test_connection_manager_multiple_connections(self):
        """Test managing multiple connections."""
        from db.mongo_client import ConnectionManager
        from models.connection import Connection
        
        manager = ConnectionManager()
        
        # Add multiple connections
        conn1 = Connection(id=1, name="Dev", uri="mongodb://localhost:27017")
        conn2 = Connection(id=2, name="Staging", uri="mongodb://staging:27017")
        conn3 = Connection(id=3, name="Prod", uri="mongodb://prod:27017")
        
        wrapper1 = manager.add_connection(conn1)
        wrapper2 = manager.add_connection(conn2)
        wrapper3 = manager.add_connection(conn3)
        
        # Verify all added
        assert manager.get_connection(1) is not None
        assert manager.get_connection(2) is not None
        assert manager.get_connection(3) is not None
        
        # Set active
        manager.set_active_connection(2)
        active = manager.get_active_connection()
        assert active.connection.name == "Staging"
        
        # Remove one
        manager.remove_connection(1)
        assert manager.get_connection(1) is None
        
        # Disconnect all
        manager.disconnect_all()
        assert manager.get_connection(2) is None
        assert manager.get_connection(3) is None


class TestIntegrationTaskExecutor:
    """Integration tests for async task executor."""
    
    def test_task_with_callback(self):
        """Test task execution with callback."""
        import time
        from utils.threading_utils import TaskExecutor
        
        executor = TaskExecutor(max_workers=2)
        results = []
        
        def task():
            time.sleep(0.01)
            return "completed"
        
        def on_success(result):
            results.append(("success", result))
        
        def on_complete():
            results.append(("complete",))
        
        # Submit task - note: the wrapper doesn't return the value to the future
        future = executor.submit(task, on_success=on_success, on_complete=on_complete)
        
        # Wait for future to complete
        future.result(timeout=1.0)
        
        # Process callbacks
        executor.process_ui_callbacks()
        
        # Verify callbacks were called
        assert len(results) >= 1
        assert any("success" in r for r in results)
        
        executor.shutdown()
    
    def test_multiple_concurrent_tasks(self):
        """Test multiple tasks running concurrently."""
        import time
        from utils.threading_utils import TaskExecutor
        
        executor = TaskExecutor(max_workers=4)
        results = []
        
        def slow_task(n):
            time.sleep(0.01)
            return n * 2
        
        def on_success(result):
            results.append(result)
        
        # Submit multiple tasks
        futures = []
        for i in range(5):
            f = executor.submit(slow_task, i, on_success=on_success)
            futures.append(f)
        
        # Wait for all futures
        for f in futures:
            f.result(timeout=2.0)
        
        # Process callbacks
        executor.process_ui_callbacks()
        
        # Verify results (order may vary due to concurrency)
        assert len(results) == 5
        assert sorted(results) == [0, 2, 4, 6, 8]
        
        executor.shutdown()
