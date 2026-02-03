"""Tests for MongoDB client wrapper (mocked, no real MongoDB connection)."""
import pytest
from unittest.mock import Mock, MagicMock, patch
from bson import ObjectId

from models.connection import Connection, TLSConfig
from db.mongo_client import MongoClientWrapper, ConnectionManager, get_connection_manager


@pytest.fixture
def sample_connection():
    """Create a sample Connection object for testing."""
    return Connection(
        id=1,
        name="test_connection",
        uri="mongodb://localhost:27017"
    )


class TestMongoClientWrapper:
    """Tests for MongoClientWrapper."""
    
    @pytest.fixture
    def wrapper(self, sample_connection):
        """Create a MongoClientWrapper without connecting."""
        return MongoClientWrapper(sample_connection)
    
    def test_initialization(self, sample_connection):
        """Test MongoClientWrapper initialization."""
        wrapper = MongoClientWrapper(sample_connection)
        
        assert wrapper.connection == sample_connection
        assert wrapper._client is None
        assert wrapper._connected == False
        assert wrapper.last_error is None
    
    def test_is_connected_false_initially(self, wrapper):
        """Test is_connected is False initially."""
        assert wrapper.is_connected == False
    
    @patch('db.mongo_client.MongoClient')
    @patch('db.mongo_client.get_config_store')
    def test_connect_success(self, mock_config_store, mock_client_class, sample_connection):
        """Test successful connection."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.admin.command.return_value = {"ok": 1}
        mock_store = MagicMock()
        mock_config_store.return_value = mock_store
        
        wrapper = MongoClientWrapper(sample_connection)
        result = wrapper.connect()
        
        assert result == True
        assert wrapper.is_connected == True
        assert wrapper._client is not None
    
    @patch('db.mongo_client.MongoClient')
    def test_connect_timeout(self, mock_client_class, sample_connection):
        """Test connection timeout."""
        from pymongo.errors import ServerSelectionTimeoutError
        mock_client_class.side_effect = ServerSelectionTimeoutError("timeout")
        
        wrapper = MongoClientWrapper(sample_connection)
        result = wrapper.connect()
        
        assert result == False
        assert wrapper.is_connected == False
        assert "timeout" in wrapper.last_error.lower()
    
    @patch('db.mongo_client.MongoClient')
    @patch('db.mongo_client.get_config_store')
    def test_disconnect(self, mock_config_store, mock_client_class, sample_connection):
        """Test disconnecting from MongoDB."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.admin.command.return_value = {"ok": 1}
        mock_store = MagicMock()
        mock_config_store.return_value = mock_store
        
        wrapper = MongoClientWrapper(sample_connection)
        wrapper.connect()
        wrapper.disconnect()
        
        assert wrapper.is_connected == False
        assert wrapper._client is None
        mock_client.close.assert_called_once()
    
    @patch('db.mongo_client.MongoClient')
    def test_test_connection_success(self, mock_client_class, sample_connection):
        """Test connection test success."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.admin.command.return_value = {"ok": 1}
        mock_client.server_info.return_value = {"version": "5.0.0"}
        
        wrapper = MongoClientWrapper(sample_connection)
        success, message = wrapper.test_connection()
        
        assert success == True
        assert "5.0.0" in message
    
    @patch('db.mongo_client.MongoClient')
    def test_test_connection_failure(self, mock_client_class, sample_connection):
        """Test connection test failure."""
        from pymongo.errors import ServerSelectionTimeoutError
        mock_client_class.side_effect = ServerSelectionTimeoutError("timeout")
        
        wrapper = MongoClientWrapper(sample_connection)
        success, message = wrapper.test_connection()
        
        assert success == False
        assert "timeout" in message.lower()
    
    def test_list_databases_not_connected(self, wrapper):
        """Test listing databases when not connected."""
        result = wrapper.list_databases()
        assert result == []
    
    @patch('db.mongo_client.MongoClient')
    @patch('db.mongo_client.get_config_store')
    def test_list_databases(self, mock_config_store, mock_client_class, sample_connection):
        """Test listing databases."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.admin.command.return_value = {"ok": 1}
        mock_client.list_database_names.return_value = ["admin", "test"]
        
        mock_db = MagicMock()
        mock_client.__getitem__.return_value = mock_db
        mock_db.command.return_value = {"dataSize": 1000, "collections": 5}
        
        mock_store = MagicMock()
        mock_config_store.return_value = mock_store
        
        wrapper = MongoClientWrapper(sample_connection)
        wrapper.connect()
        result = wrapper.list_databases()
        
        assert len(result) == 2
        assert result[0]["name"] == "admin"
        assert result[1]["name"] == "test"
    
    def test_list_collections_not_connected(self, wrapper):
        """Test listing collections when not connected."""
        result = wrapper.list_collections("testdb")
        assert result == []
    
    def test_find_documents_not_connected(self, wrapper):
        """Test finding documents when not connected."""
        docs, total = wrapper.find_documents("testdb", "users")
        assert docs == []
        assert total == 0
    
    @patch('db.mongo_client.MongoClient')
    @patch('db.mongo_client.get_config_store')
    def test_find_documents(self, mock_config_store, mock_client_class, sample_connection):
        """Test finding documents."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.admin.command.return_value = {"ok": 1}
        
        mock_db = MagicMock()
        mock_collection = MagicMock()
        mock_client.__getitem__.return_value = mock_db
        mock_db.__getitem__.return_value = mock_collection
        
        test_docs = [
            {"_id": ObjectId(), "name": "John"},
            {"_id": ObjectId(), "name": "Jane"},
        ]
        mock_cursor = MagicMock()
        mock_collection.find.return_value = mock_cursor
        mock_cursor.skip.return_value = mock_cursor
        mock_cursor.limit.return_value = mock_cursor
        mock_cursor.__iter__ = Mock(return_value=iter(test_docs))
        mock_collection.count_documents.return_value = 2
        
        mock_store = MagicMock()
        mock_config_store.return_value = mock_store
        
        wrapper = MongoClientWrapper(sample_connection)
        wrapper.connect()
        docs, total = wrapper.find_documents("testdb", "users")
        
        assert total == 2
        assert len(docs) == 2
    
    def test_insert_document_not_connected(self, wrapper):
        """Test inserting document when not connected."""
        result = wrapper.insert_document("testdb", "users", {"name": "Test"})
        assert result is None
    
    @patch('db.mongo_client.MongoClient')
    @patch('db.mongo_client.get_config_store')
    def test_insert_document(self, mock_config_store, mock_client_class, sample_connection):
        """Test inserting a document."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.admin.command.return_value = {"ok": 1}
        
        mock_db = MagicMock()
        mock_collection = MagicMock()
        mock_client.__getitem__.return_value = mock_db
        mock_db.__getitem__.return_value = mock_collection
        
        new_id = ObjectId()
        mock_result = MagicMock()
        mock_result.inserted_id = new_id
        mock_collection.insert_one.return_value = mock_result
        
        mock_store = MagicMock()
        mock_config_store.return_value = mock_store
        
        wrapper = MongoClientWrapper(sample_connection)
        wrapper.connect()
        result = wrapper.insert_document("testdb", "users", {"name": "New User"})
        
        assert result == str(new_id)
        mock_collection.insert_one.assert_called_once()
    
    def test_update_document_not_connected(self, wrapper):
        """Test updating document when not connected."""
        result = wrapper.update_document("testdb", "users", {"_id": ObjectId()}, {"name": "Updated"})
        assert result == 0
    
    @patch('db.mongo_client.MongoClient')
    @patch('db.mongo_client.get_config_store')
    def test_update_document(self, mock_config_store, mock_client_class, sample_connection):
        """Test updating a document."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.admin.command.return_value = {"ok": 1}
        
        mock_db = MagicMock()
        mock_collection = MagicMock()
        mock_client.__getitem__.return_value = mock_db
        mock_db.__getitem__.return_value = mock_collection
        
        mock_result = MagicMock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result
        
        mock_store = MagicMock()
        mock_config_store.return_value = mock_store
        
        wrapper = MongoClientWrapper(sample_connection)
        wrapper.connect()
        result = wrapper.update_document(
            "testdb", "users",
            {"_id": ObjectId()},
            {"$set": {"name": "Updated"}}
        )
        
        assert result == 1
    
    def test_delete_document_not_connected(self, wrapper):
        """Test deleting document when not connected."""
        result = wrapper.delete_document("testdb", "users", {"_id": ObjectId()})
        assert result == 0
    
    @patch('db.mongo_client.MongoClient')
    @patch('db.mongo_client.get_config_store')
    def test_delete_document(self, mock_config_store, mock_client_class, sample_connection):
        """Test deleting a document."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.admin.command.return_value = {"ok": 1}
        
        mock_db = MagicMock()
        mock_collection = MagicMock()
        mock_client.__getitem__.return_value = mock_db
        mock_db.__getitem__.return_value = mock_collection
        
        mock_result = MagicMock()
        mock_result.deleted_count = 1
        mock_collection.delete_one.return_value = mock_result
        
        mock_store = MagicMock()
        mock_config_store.return_value = mock_store
        
        wrapper = MongoClientWrapper(sample_connection)
        wrapper.connect()
        result = wrapper.delete_document("testdb", "users", {"_id": ObjectId()})
        
        assert result == 1
    
    def test_aggregate_not_connected(self, wrapper):
        """Test aggregation when not connected."""
        result = wrapper.aggregate("testdb", "users", [{"$match": {}}])
        assert result == []
    
    @patch('db.mongo_client.MongoClient')
    @patch('db.mongo_client.get_config_store')
    def test_aggregate(self, mock_config_store, mock_client_class, sample_connection):
        """Test aggregation pipeline."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        mock_client.admin.command.return_value = {"ok": 1}
        
        mock_db = MagicMock()
        mock_collection = MagicMock()
        mock_client.__getitem__.return_value = mock_db
        mock_db.__getitem__.return_value = mock_collection
        
        mock_collection.aggregate.return_value = [
            {"_id": "group1", "count": 10},
            {"_id": "group2", "count": 20},
        ]
        
        mock_store = MagicMock()
        mock_config_store.return_value = mock_store
        
        wrapper = MongoClientWrapper(sample_connection)
        wrapper.connect()
        result = wrapper.aggregate("testdb", "users", [{"$group": {"_id": "$type", "count": {"$sum": 1}}}])
        
        assert len(result) == 2
    
    def test_create_database_not_connected(self, wrapper):
        """Test creating database when not connected."""
        result = wrapper.create_database("newdb")
        assert result == False
    
    def test_drop_database_not_connected(self, wrapper):
        """Test dropping database when not connected."""
        result = wrapper.drop_database("olddb")
        assert result == False
    
    def test_create_collection_not_connected(self, wrapper):
        """Test creating collection when not connected."""
        result = wrapper.create_collection("testdb", "newcoll")
        assert result == False
    
    def test_drop_collection_not_connected(self, wrapper):
        """Test dropping collection when not connected."""
        result = wrapper.drop_collection("testdb", "oldcoll")
        assert result == False
    
    def test_list_indexes_not_connected(self, wrapper):
        """Test listing indexes when not connected."""
        result = wrapper.list_indexes("testdb", "users")
        assert result == []
    
    def test_create_index_not_connected(self, wrapper):
        """Test creating index when not connected."""
        result = wrapper.create_index("testdb", "users", [("email", 1)])
        assert result is None
    
    def test_drop_index_not_connected(self, wrapper):
        """Test dropping index when not connected."""
        result = wrapper.drop_index("testdb", "users", "email_1")
        assert result == False
    
    def test_get_server_status_not_connected(self, wrapper):
        """Test getting server status when not connected."""
        result = wrapper.get_server_status()
        assert result == {}
    
    def test_get_server_info_not_connected(self, wrapper):
        """Test getting server info when not connected."""
        result = wrapper.get_server_info()
        assert result == {}


class TestConnectionManager:
    """Tests for ConnectionManager."""
    
    @pytest.fixture
    def manager(self):
        """Create a ConnectionManager."""
        return ConnectionManager()
    
    def test_initialization(self, manager):
        """Test ConnectionManager initialization."""
        assert manager._connections == {}
        assert manager._active_connection_id is None
    
    def test_add_connection(self, manager, sample_connection):
        """Test adding a connection."""
        wrapper = manager.add_connection(sample_connection)
        
        assert wrapper is not None
        assert isinstance(wrapper, MongoClientWrapper)
        assert 1 in manager._connections
    
    def test_get_connection(self, manager, sample_connection):
        """Test getting a connection by ID."""
        manager.add_connection(sample_connection)
        
        wrapper = manager.get_connection(1)
        
        assert wrapper is not None
        assert isinstance(wrapper, MongoClientWrapper)
    
    def test_get_nonexistent_connection(self, manager):
        """Test getting a connection that doesn't exist."""
        wrapper = manager.get_connection(999)
        
        assert wrapper is None
    
    def test_remove_connection(self, manager, sample_connection):
        """Test removing a connection."""
        manager.add_connection(sample_connection)
        manager.remove_connection(1)
        
        assert 1 not in manager._connections
    
    def test_set_and_get_active_connection(self, manager, sample_connection):
        """Test setting and getting active connection."""
        manager.add_connection(sample_connection)
        manager.set_active_connection(1)
        
        assert manager._active_connection_id == 1
        
        active = manager.get_active_connection()
        assert active is not None
    
    def test_get_active_connection_when_none_set(self, manager):
        """Test getting active connection when none is set."""
        active = manager.get_active_connection()
        assert active is None
    
    def test_disconnect_all(self, manager):
        """Test disconnecting all connections."""
        conn1 = Connection(id=1, name="test1", uri="mongodb://localhost:27017")
        conn2 = Connection(id=2, name="test2", uri="mongodb://localhost:27018")
        conn3 = Connection(id=3, name="test3", uri="mongodb://localhost:27019")
        
        manager.add_connection(conn1)
        manager.add_connection(conn2)
        manager.add_connection(conn3)
        
        manager.disconnect_all()
        
        assert len(manager._connections) == 0
        assert manager._active_connection_id is None


class TestGetConnectionManager:
    """Tests for get_connection_manager singleton."""
    
    def test_returns_connection_manager(self):
        """Test that get_connection_manager returns a ConnectionManager."""
        manager = get_connection_manager()
        assert isinstance(manager, ConnectionManager)
    
    def test_returns_same_instance(self):
        """Test that get_connection_manager returns the same instance."""
        manager1 = get_connection_manager()
        manager2 = get_connection_manager()
        assert manager1 is manager2
