"""Tests for data models."""
import pytest
from datetime import datetime
from models.connection import Connection, SSHConfig, TLSConfig, QueryHistoryItem, SavedQuery


class TestConnection:
    """Tests for Connection model."""
    
    def test_connection_default_values(self):
        """Test Connection has correct default values."""
        conn = Connection(name="Test", uri="mongodb://localhost:27017")
        
        assert conn.name == "Test"
        assert conn.uri == "mongodb://localhost:27017"
        assert conn.id is None
        assert conn.is_favorite == False
        assert conn.color == (0, 237, 100)
        # ssh_config and tls_config are initialized with default instances
        assert conn.ssh_config is not None
        assert conn.tls_config is not None
        assert conn.ssh_config.enabled == False
        assert conn.tls_config.enabled == False
    
    def test_connection_to_dict(self):
        """Test Connection serialization."""
        conn = Connection(
            id=1,
            name="Production",
            uri="mongodb://prod:27017",
            is_favorite=True,
            color=(255, 0, 0)
        )
        
        data = conn.to_dict()
        
        assert data["id"] == 1
        assert data["name"] == "Production"
        assert data["uri"] == "mongodb://prod:27017"
        assert data["is_favorite"] == True
        # color is converted to list in to_dict
        assert data["color"] == [255, 0, 0]
    
    def test_connection_from_dict(self):
        """Test Connection deserialization."""
        data = {
            "id": 2,
            "name": "Staging",
            "uri": "mongodb://staging:27017",
            "is_favorite": False,
            "color": [0, 255, 0],
            "ssh_config": {},
            "tls_config": {}
        }
        
        conn = Connection.from_dict(data)
        
        assert conn.id == 2
        assert conn.name == "Staging"
        assert conn.uri == "mongodb://staging:27017"
        assert conn.is_favorite == False
        assert conn.color == (0, 255, 0)
    
    def test_connection_roundtrip(self):
        """Test Connection serialization roundtrip."""
        original = Connection(
            id=3,
            name="Test",
            uri="mongodb://test:27017",
            is_favorite=True,
            color=(100, 150, 200)
        )
        
        data = original.to_dict()
        restored = Connection.from_dict(data)
        
        assert restored.id == original.id
        assert restored.name == original.name
        assert restored.uri == original.uri
        assert restored.is_favorite == original.is_favorite
        assert restored.color == original.color


class TestSSHConfig:
    """Tests for SSHConfig model."""
    
    def test_ssh_config_defaults(self):
        """Test SSHConfig default values."""
        ssh = SSHConfig(host="bastion.example.com", username="admin")
        
        assert ssh.host == "bastion.example.com"
        assert ssh.username == "admin"
        assert ssh.port == 22
        # password defaults to empty string
        assert ssh.password == ""
        # private_key_path defaults to empty string
        assert ssh.private_key_path == ""
    
    def test_ssh_config_to_dict(self):
        """Test SSHConfig serialization."""
        ssh = SSHConfig(
            host="jump.server.com",
            port=2222,
            username="jumpuser",
            private_key_path="/home/user/.ssh/id_rsa"
        )
        
        data = ssh.to_dict()
        
        assert data["host"] == "jump.server.com"
        assert data["port"] == 2222
        assert data["username"] == "jumpuser"
        assert data["private_key_path"] == "/home/user/.ssh/id_rsa"
    
    def test_ssh_config_from_dict(self):
        """Test SSHConfig deserialization."""
        data = {
            "host": "ssh.example.com",
            "port": 22,
            "username": "sshuser",
            "password": "secret",
            "private_key_path": None
        }
        
        ssh = SSHConfig.from_dict(data)
        
        assert ssh.host == "ssh.example.com"
        assert ssh.port == 22
        assert ssh.username == "sshuser"
        assert ssh.password == "secret"


class TestTLSConfig:
    """Tests for TLSConfig model."""
    
    def test_tls_config_defaults(self):
        """Test TLSConfig default values."""
        tls = TLSConfig()
        
        assert tls.enabled == False
        # ca_file, cert_file, key_file default to empty strings
        assert tls.ca_file == ""
        assert tls.cert_file == ""
        assert tls.key_file == ""
        assert tls.allow_invalid_certificates == False
        assert tls.allow_invalid_hostnames == False
    
    def test_tls_config_to_dict(self):
        """Test TLSConfig serialization."""
        tls = TLSConfig(
            enabled=True,
            ca_file="/path/to/ca.pem",
            allow_invalid_certificates=True
        )
        
        data = tls.to_dict()
        
        assert data["enabled"] == True
        assert data["ca_file"] == "/path/to/ca.pem"
        assert data["allow_invalid_certificates"] == True
    
    def test_tls_config_from_dict(self):
        """Test TLSConfig deserialization."""
        data = {
            "enabled": True,
            "ca_file": "/certs/ca.pem",
            "cert_file": "/certs/client.pem",
            "key_file": "/certs/client.key",
            "allow_invalid_certificates": False,
            "allow_invalid_hostnames": False
        }
        
        tls = TLSConfig.from_dict(data)
        
        assert tls.enabled == True
        assert tls.ca_file == "/certs/ca.pem"
        assert tls.cert_file == "/certs/client.pem"


class TestQueryHistoryItem:
    """Tests for QueryHistoryItem model."""
    
    def test_query_history_item_creation(self):
        """Test QueryHistoryItem creation."""
        now = datetime.now()
        item = QueryHistoryItem(
            connection_id=1,
            database="testdb",
            collection="users",
            query_type="find",
            query='{"name": "John"}',
            execution_time_ms=15.5,
            documents_affected=10,
            timestamp=now
        )
        
        assert item.connection_id == 1
        assert item.database == "testdb"
        assert item.collection == "users"
        assert item.query_type == "find"
        assert item.query == '{"name": "John"}'
        assert item.execution_time_ms == 15.5
        assert item.documents_affected == 10
        assert item.timestamp == now
    
    def test_query_history_item_roundtrip(self):
        """Test QueryHistoryItem serialization roundtrip."""
        original = QueryHistoryItem(
            id=5,
            connection_id=2,
            database="mydb",
            collection="products",
            query_type="aggregate",
            query='[{"$match": {}}]',
            execution_time_ms=100.0,
            documents_affected=50,
            timestamp=datetime(2026, 1, 15, 10, 30, 0)
        )
        
        data = original.to_dict()
        restored = QueryHistoryItem.from_dict(data)
        
        assert restored.id == original.id
        assert restored.database == original.database
        assert restored.query_type == original.query_type


class TestSavedQuery:
    """Tests for SavedQuery model."""
    
    def test_saved_query_creation(self):
        """Test SavedQuery creation."""
        query = SavedQuery(
            name="Find active users",
            connection_id=1,
            database="app",
            collection="users",
            query_type="find",
            query='{"status": "active"}'
        )
        
        assert query.name == "Find active users"
        assert query.query_type == "find"
        assert query.query == '{"status": "active"}'
    
    def test_saved_query_roundtrip(self):
        """Test SavedQuery serialization roundtrip."""
        original = SavedQuery(
            id=10,
            name="Monthly sales",
            connection_id=3,
            database="sales",
            collection="orders",
            query_type="aggregate",
            query='[{"$group": {"_id": "$month"}}]',
            description="Get monthly sales totals"
        )
        
        data = original.to_dict()
        restored = SavedQuery.from_dict(data)
        
        assert restored.name == original.name
        assert restored.description == original.description
