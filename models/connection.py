"""Connection model for MongoDB connections."""
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime
import json


@dataclass
class SSHConfig:
    """SSH tunnel configuration."""
    enabled: bool = False
    host: str = ""
    port: int = 22
    username: str = ""
    private_key_path: str = ""
    password: str = ""  # For key passphrase or password auth

    def to_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "private_key_path": self.private_key_path,
            "password": self.password,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SSHConfig":
        return cls(**data) if data else cls()


@dataclass
class TLSConfig:
    """TLS/SSL configuration."""
    enabled: bool = False
    ca_file: str = ""
    cert_file: str = ""
    key_file: str = ""
    allow_invalid_certificates: bool = False
    allow_invalid_hostnames: bool = False

    def to_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "ca_file": self.ca_file,
            "cert_file": self.cert_file,
            "key_file": self.key_file,
            "allow_invalid_certificates": self.allow_invalid_certificates,
            "allow_invalid_hostnames": self.allow_invalid_hostnames,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TLSConfig":
        return cls(**data) if data else cls()


@dataclass
class Connection:
    """MongoDB connection configuration."""
    id: Optional[int] = None
    name: str = "New Connection"
    uri: str = "mongodb://localhost:27017"
    color: tuple[int, int, int] = (0, 237, 100)  # MongoDB green
    ssh_config: SSHConfig = field(default_factory=SSHConfig)
    tls_config: TLSConfig = field(default_factory=TLSConfig)
    last_used: Optional[datetime] = None
    is_favorite: bool = False
    
    # Runtime state (not persisted)
    is_connected: bool = False
    databases: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary for storage."""
        return {
            "id": self.id,
            "name": self.name,
            "uri": self.uri,
            "color": list(self.color),
            "ssh_config": self.ssh_config.to_dict(),
            "tls_config": self.tls_config.to_dict(),
            "last_used": self.last_used.isoformat() if self.last_used else None,
            "is_favorite": self.is_favorite,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Connection":
        """Create from dictionary."""
        return cls(
            id=data.get("id"),
            name=data.get("name", "New Connection"),
            uri=data.get("uri", "mongodb://localhost:27017"),
            color=tuple(data.get("color", [0, 237, 100])),
            ssh_config=SSHConfig.from_dict(data.get("ssh_config", {})),
            tls_config=TLSConfig.from_dict(data.get("tls_config", {})),
            last_used=datetime.fromisoformat(data["last_used"]) if data.get("last_used") else None,
            is_favorite=data.get("is_favorite", False),
        )

    def get_display_uri(self) -> str:
        """Get URI with password masked for display."""
        import re
        # Mask password in URI
        return re.sub(r'://([^:]+):([^@]+)@', r'://\1:****@', self.uri)


@dataclass
class QueryHistoryItem:
    """Query history entry."""
    id: Optional[int] = None
    connection_id: int = 0
    database: str = ""
    collection: str = ""
    query_type: str = "find"  # find, aggregate, update, delete, insert
    query: str = ""
    execution_time_ms: float = 0
    documents_affected: int = 0
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "connection_id": self.connection_id,
            "database": self.database,
            "collection": self.collection,
            "query_type": self.query_type,
            "query": self.query,
            "execution_time_ms": self.execution_time_ms,
            "documents_affected": self.documents_affected,
            "timestamp": self.timestamp.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "QueryHistoryItem":
        return cls(
            id=data.get("id"),
            connection_id=data.get("connection_id", 0),
            database=data.get("database", ""),
            collection=data.get("collection", ""),
            query_type=data.get("query_type", "find"),
            query=data.get("query", ""),
            execution_time_ms=data.get("execution_time_ms", 0),
            documents_affected=data.get("documents_affected", 0),
            timestamp=datetime.fromisoformat(data["timestamp"]) if data.get("timestamp") else datetime.now(),
        )


@dataclass
class SavedQuery:
    """Saved/favorited query."""
    id: Optional[int] = None
    name: str = ""
    description: str = ""
    connection_id: Optional[int] = None  # None = available for all connections
    database: str = ""
    collection: str = ""
    query_type: str = "find"
    query: str = ""
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "connection_id": self.connection_id,
            "database": self.database,
            "collection": self.collection,
            "query_type": self.query_type,
            "query": self.query,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SavedQuery":
        return cls(
            id=data.get("id"),
            name=data.get("name", ""),
            description=data.get("description", ""),
            connection_id=data.get("connection_id"),
            database=data.get("database", ""),
            collection=data.get("collection", ""),
            query_type=data.get("query_type", "find"),
            query=data.get("query", ""),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
        )
