"""MongoDB client wrapper for MongoDB Explorer."""
import re
from typing import Optional, Any
from datetime import datetime
import time
from contextlib import contextmanager

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.collection import Collection
from pymongo.errors import (
    ConnectionFailure, 
    OperationFailure, 
    ServerSelectionTimeoutError,
    ConfigurationError
)
from bson import ObjectId

from models.connection import Connection, SSHConfig, TLSConfig
from db.config_store import get_config_store


class MongoClientWrapper:
    """Wrapper around PyMongo client with connection management."""
    
    def __init__(self, connection: Connection):
        self.connection = connection
        self._client: Optional[MongoClient] = None
        self._ssh_tunnel = None  # For SSH tunnel support
        self._connected = False
        self._last_error: Optional[str] = None
    
    @property
    def is_connected(self) -> bool:
        return self._connected and self._client is not None
    
    @property
    def last_error(self) -> Optional[str]:
        return self._last_error
    
    def connect(self, timeout_ms: int = 5000) -> bool:
        """
        Establish connection to MongoDB.
        Returns True if successful, False otherwise.
        """
        try:
            self._last_error = None
            
            # Build connection options
            options = {
                "serverSelectionTimeoutMS": timeout_ms,
                "connectTimeoutMS": timeout_ms,
                "socketTimeoutMS": 30000,
                "retryWrites": True,
                "retryReads": True,
            }
            
            # Handle TLS configuration
            if self.connection.tls_config.enabled:
                tls = self.connection.tls_config
                options["tls"] = True
                if tls.ca_file:
                    options["tlsCAFile"] = tls.ca_file
                if tls.cert_file:
                    options["tlsCertificateKeyFile"] = tls.cert_file
                if tls.allow_invalid_certificates:
                    options["tlsAllowInvalidCertificates"] = True
                if tls.allow_invalid_hostnames:
                    options["tlsAllowInvalidHostnames"] = True
            
            # TODO: SSH tunnel support would go here
            # if self.connection.ssh_config.enabled:
            #     self._setup_ssh_tunnel()
            
            # Create client
            self._client = MongoClient(self.connection.uri, **options)
            
            # Test connection with a simple command
            self._client.admin.command("ping")
            
            self._connected = True
            
            # Update last used timestamp
            if self.connection.id:
                get_config_store().update_connection_last_used(self.connection.id)
            
            return True
            
        except ServerSelectionTimeoutError as e:
            self._last_error = f"Connection timeout: Could not reach server"
            self._connected = False
            return False
        except ConnectionFailure as e:
            self._last_error = f"Connection failed: {str(e)}"
            self._connected = False
            return False
        except ConfigurationError as e:
            self._last_error = f"Configuration error: {str(e)}"
            self._connected = False
            return False
        except Exception as e:
            self._last_error = f"Unexpected error: {str(e)}"
            self._connected = False
            return False
    
    def disconnect(self):
        """Close the connection."""
        if self._client:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None
        
        if self._ssh_tunnel:
            try:
                self._ssh_tunnel.stop()
            except Exception:
                pass
            self._ssh_tunnel = None
        
        self._connected = False
    
    def test_connection(self, timeout_ms: int = 3000) -> tuple[bool, str]:
        """Test if connection is valid. Returns (success, message)."""
        try:
            client = MongoClient(
                self.connection.uri,
                serverSelectionTimeoutMS=timeout_ms,
                connectTimeoutMS=timeout_ms
            )
            
            # Ping the server
            start = time.time()
            client.admin.command("ping")
            latency = (time.time() - start) * 1000
            
            # Get server info
            server_info = client.server_info()
            version = server_info.get("version", "unknown")
            
            client.close()
            
            return True, f"Connected to MongoDB {version} ({latency:.1f}ms)"
            
        except ServerSelectionTimeoutError:
            return False, "Connection timeout: Server not reachable"
        except ConnectionFailure as e:
            return False, f"Connection failed: {str(e)}"
        except OperationFailure as e:
            return False, f"Authentication failed: {str(e)}"
        except Exception as e:
            return False, f"Error: {str(e)}"
    
    # ==================== Database Operations ====================
    
    def list_databases(self) -> list[dict]:
        """List all databases with stats."""
        if not self.is_connected:
            return []
        
        try:
            result = []
            for db_info in self._client.list_database_names():
                db = self._client[db_info]
                try:
                    stats = db.command("dbStats")
                    result.append({
                        "name": db_info,
                        "sizeOnDisk": stats.get("dataSize", 0),
                        "collections": stats.get("collections", 0),
                        "empty": stats.get("dataSize", 0) == 0
                    })
                except OperationFailure:
                    # May not have permission to get stats
                    result.append({
                        "name": db_info,
                        "sizeOnDisk": 0,
                        "collections": 0,
                        "empty": False
                    })
            return result
        except Exception as e:
            self._last_error = str(e)
            return []
    
    def get_database(self, name: str) -> Optional[Database]:
        """Get a database by name."""
        if not self.is_connected:
            return None
        return self._client[name]
    
    def create_database(self, name: str) -> bool:
        """Create a database by inserting a placeholder document."""
        if not self.is_connected:
            return False
        
        try:
            # MongoDB creates databases lazily, so we create a temp collection
            db = self._client[name]
            db.create_collection("_mongo_explorer_temp")
            db.drop_collection("_mongo_explorer_temp")
            return True
        except Exception as e:
            self._last_error = str(e)
            return False
    
    def drop_database(self, name: str) -> bool:
        """Drop a database."""
        if not self.is_connected:
            return False
        
        try:
            self._client.drop_database(name)
            return True
        except Exception as e:
            self._last_error = str(e)
            return False
    
    # ==================== Collection Operations ====================
    
    def list_collections(self, database: str) -> list[dict]:
        """List all collections in a database with stats."""
        if not self.is_connected:
            return []
        
        try:
            db = self._client[database]
            result = []
            
            for coll_info in db.list_collection_names():
                try:
                    stats = db.command("collStats", coll_info)
                    result.append({
                        "name": coll_info,
                        "type": "collection",
                        "count": stats.get("count", 0),
                        "size": stats.get("size", 0),
                        "avgObjSize": stats.get("avgObjSize", 0),
                        "storageSize": stats.get("storageSize", 0),
                        "indexes": stats.get("nindexes", 0),
                        "capped": stats.get("capped", False)
                    })
                except OperationFailure:
                    # May be a view or no permission
                    result.append({
                        "name": coll_info,
                        "type": "collection",
                        "count": 0,
                        "size": 0,
                        "avgObjSize": 0,
                        "storageSize": 0,
                        "indexes": 0,
                        "capped": False
                    })
            
            return sorted(result, key=lambda x: x["name"])
        except Exception as e:
            self._last_error = str(e)
            return []
    
    def get_collection(self, database: str, collection: str) -> Optional[Collection]:
        """Get a collection by name."""
        if not self.is_connected:
            return None
        return self._client[database][collection]
    
    def create_collection(
        self, 
        database: str, 
        collection: str,
        capped: bool = False,
        size: Optional[int] = None,
        max_docs: Optional[int] = None
    ) -> bool:
        """Create a collection."""
        if not self.is_connected:
            return False
        
        try:
            options = {}
            if capped:
                options["capped"] = True
                options["size"] = size or 1048576  # 1MB default
                if max_docs:
                    options["max"] = max_docs
            
            self._client[database].create_collection(collection, **options)
            return True
        except Exception as e:
            self._last_error = str(e)
            return False
    
    def drop_collection(self, database: str, collection: str) -> bool:
        """Drop a collection."""
        if not self.is_connected:
            return False
        
        try:
            self._client[database].drop_collection(collection)
            return True
        except Exception as e:
            self._last_error = str(e)
            return False
    
    def rename_collection(self, database: str, old_name: str, new_name: str) -> bool:
        """Rename a collection."""
        if not self.is_connected:
            return False
        
        try:
            self._client[database][old_name].rename(new_name)
            return True
        except Exception as e:
            self._last_error = str(e)
            return False
    
    # ==================== Document Operations ====================
    
    def find_documents(
        self,
        database: str,
        collection: str,
        filter: dict = None,
        projection: dict = None,
        sort: list = None,
        skip: int = 0,
        limit: int = 50
    ) -> tuple[list[dict], int]:
        """
        Find documents in a collection.
        Returns (documents, total_count).
        """
        if not self.is_connected:
            return [], 0
        
        try:
            coll = self._client[database][collection]
            filter = filter or {}
            
            # Get total count
            total = coll.count_documents(filter)
            
            # Build query
            cursor = coll.find(filter, projection)
            
            if sort:
                cursor = cursor.sort(sort)
            
            cursor = cursor.skip(skip).limit(limit)
            
            documents = list(cursor)
            return documents, total
            
        except Exception as e:
            self._last_error = str(e)
            return [], 0
    
    def find_one(
        self,
        database: str,
        collection: str,
        filter: dict
    ) -> Optional[dict]:
        """Find a single document."""
        if not self.is_connected:
            return None
        
        try:
            return self._client[database][collection].find_one(filter)
        except Exception as e:
            self._last_error = str(e)
            return None
    
    def insert_document(
        self,
        database: str,
        collection: str,
        document: dict
    ) -> Optional[str]:
        """Insert a document. Returns the inserted ID."""
        if not self.is_connected:
            return None
        
        try:
            result = self._client[database][collection].insert_one(document)
            return str(result.inserted_id)
        except Exception as e:
            self._last_error = str(e)
            return None
    
    def insert_many_documents(
        self,
        database: str,
        collection: str,
        documents: list[dict],
        ordered: bool = True
    ) -> list[str]:
        """Insert multiple documents. Returns the inserted IDs."""
        if not self.is_connected:
            return []
        
        try:
            result = self._client[database][collection].insert_many(documents, ordered=ordered)
            return [str(id) for id in result.inserted_ids]
        except Exception as e:
            self._last_error = str(e)
            return []
    
    def update_document(
        self,
        database: str,
        collection: str,
        filter: dict,
        update: dict,
        upsert: bool = False
    ) -> int:
        """Update a single document. Returns modified count."""
        if not self.is_connected:
            return 0
        
        try:
            # Ensure update has operators
            if not any(k.startswith("$") for k in update.keys()):
                update = {"$set": update}
            
            result = self._client[database][collection].update_one(
                filter, update, upsert=upsert
            )
            return result.modified_count
        except Exception as e:
            self._last_error = str(e)
            return 0
    
    def update_many_documents(
        self,
        database: str,
        collection: str,
        filter: dict,
        update: dict,
        upsert: bool = False
    ) -> int:
        """Update multiple documents. Returns modified count."""
        if not self.is_connected:
            return 0
        
        try:
            if not any(k.startswith("$") for k in update.keys()):
                update = {"$set": update}
            
            result = self._client[database][collection].update_many(
                filter, update, upsert=upsert
            )
            return result.modified_count
        except Exception as e:
            self._last_error = str(e)
            return 0
    
    def replace_document(
        self,
        database: str,
        collection: str,
        filter: dict,
        replacement: dict,
        upsert: bool = False
    ) -> int:
        """Replace a single document. Returns modified count."""
        if not self.is_connected:
            return 0
        
        try:
            result = self._client[database][collection].replace_one(
                filter, replacement, upsert=upsert
            )
            return result.modified_count
        except Exception as e:
            self._last_error = str(e)
            return 0
    
    def delete_document(
        self,
        database: str,
        collection: str,
        filter: dict
    ) -> int:
        """Delete a single document. Returns deleted count."""
        if not self.is_connected:
            return 0
        
        try:
            result = self._client[database][collection].delete_one(filter)
            return result.deleted_count
        except Exception as e:
            self._last_error = str(e)
            return 0
    
    def delete_many_documents(
        self,
        database: str,
        collection: str,
        filter: dict
    ) -> int:
        """Delete multiple documents. Returns deleted count."""
        if not self.is_connected:
            return 0
        
        try:
            result = self._client[database][collection].delete_many(filter)
            return result.deleted_count
        except Exception as e:
            self._last_error = str(e)
            return 0
    
    # ==================== Aggregation ====================
    
    def aggregate(
        self,
        database: str,
        collection: str,
        pipeline: list[dict],
        allow_disk_use: bool = True
    ) -> list[dict]:
        """Run an aggregation pipeline."""
        if not self.is_connected:
            return []
        
        try:
            cursor = self._client[database][collection].aggregate(
                pipeline, allowDiskUse=allow_disk_use
            )
            return list(cursor)
        except Exception as e:
            self._last_error = str(e)
            return []
    
    def explain(
        self,
        database: str,
        collection: str,
        query: dict,
        verbosity: str = "executionStats"
    ) -> dict:
        """Explain a query."""
        if not self.is_connected:
            return {}
        
        try:
            return self._client[database][collection].find(query).explain(verbosity)
        except Exception as e:
            self._last_error = str(e)
            return {}
    
    # ==================== Index Operations ====================
    
    def list_indexes(self, database: str, collection: str) -> list[dict]:
        """List all indexes on a collection."""
        if not self.is_connected:
            return []
        
        try:
            indexes = []
            for idx in self._client[database][collection].list_indexes():
                indexes.append({
                    "name": idx.get("name"),
                    "key": idx.get("key"),
                    "unique": idx.get("unique", False),
                    "sparse": idx.get("sparse", False),
                    "ttl": idx.get("expireAfterSeconds"),
                    "background": idx.get("background", False),
                    "partial": idx.get("partialFilterExpression"),
                })
            return indexes
        except Exception as e:
            self._last_error = str(e)
            return []
    
    def create_index(
        self,
        database: str,
        collection: str,
        keys: list[tuple[str, int]],
        name: Optional[str] = None,
        unique: bool = False,
        sparse: bool = False,
        ttl: Optional[int] = None,
        background: bool = True
    ) -> Optional[str]:
        """Create an index. Returns the index name."""
        if not self.is_connected:
            return None
        
        try:
            options = {"background": background}
            if name:
                options["name"] = name
            if unique:
                options["unique"] = True
            if sparse:
                options["sparse"] = True
            if ttl is not None:
                options["expireAfterSeconds"] = ttl
            
            return self._client[database][collection].create_index(keys, **options)
        except Exception as e:
            self._last_error = str(e)
            return None
    
    def drop_index(self, database: str, collection: str, index_name: str) -> bool:
        """Drop an index."""
        if not self.is_connected:
            return False
        
        try:
            self._client[database][collection].drop_index(index_name)
            return True
        except Exception as e:
            self._last_error = str(e)
            return False
    
    def get_index_stats(self, database: str, collection: str) -> list[dict]:
        """Get index usage statistics."""
        if not self.is_connected:
            return []
        
        try:
            pipeline = [{"$indexStats": {}}]
            return list(self._client[database][collection].aggregate(pipeline))
        except Exception as e:
            self._last_error = str(e)
            return []
    
    # ==================== Server Operations ====================
    
    def get_server_status(self) -> dict:
        """Get server status."""
        if not self.is_connected:
            return {}
        
        try:
            return self._client.admin.command("serverStatus")
        except Exception as e:
            self._last_error = str(e)
            return {}
    
    def get_server_info(self) -> dict:
        """Get basic server info."""
        if not self.is_connected:
            return {}
        
        try:
            return self._client.server_info()
        except Exception as e:
            self._last_error = str(e)
            return {}
    
    def get_current_op(self) -> list[dict]:
        """Get current operations."""
        if not self.is_connected:
            return []
        
        try:
            result = self._client.admin.command("currentOp")
            return result.get("inprog", [])
        except Exception as e:
            self._last_error = str(e)
            return []
    
    def get_replica_set_status(self) -> dict:
        """Get replica set status."""
        if not self.is_connected:
            return {}
        
        try:
            return self._client.admin.command("replSetGetStatus")
        except OperationFailure:
            # Not a replica set
            return {}
        except Exception as e:
            self._last_error = str(e)
            return {}
    
    # ==================== Schema Analysis ====================
    
    def analyze_schema(
        self,
        database: str,
        collection: str,
        sample_size: int = 100
    ) -> dict[str, dict]:
        """
        Analyze collection schema by sampling documents.
        Returns a dict of field paths to their type statistics.
        """
        if not self.is_connected:
            return {}
        
        try:
            from utils.json_helpers import get_type_name
            
            coll = self._client[database][collection]
            documents = list(coll.aggregate([{"$sample": {"size": sample_size}}]))
            
            if not documents:
                return {}
            
            schema = {}
            
            def analyze_value(path: str, value: Any, schema: dict):
                if path not in schema:
                    schema[path] = {"types": {}, "count": 0, "samples": []}
                
                type_name = get_type_name(value)
                schema[path]["types"][type_name] = schema[path]["types"].get(type_name, 0) + 1
                schema[path]["count"] += 1
                
                # Store sample values (up to 5)
                if len(schema[path]["samples"]) < 5:
                    if type_name not in ["object", "array"]:
                        schema[path]["samples"].append(value)
                
                # Recurse into objects
                if isinstance(value, dict):
                    for k, v in value.items():
                        analyze_value(f"{path}.{k}", v, schema)
                elif isinstance(value, list) and value:
                    # Analyze first few array elements
                    for i, item in enumerate(value[:3]):
                        analyze_value(f"{path}[]", item, schema)
            
            for doc in documents:
                for key, value in doc.items():
                    analyze_value(key, value, schema)
            
            # Calculate percentages
            total_docs = len(documents)
            for field_info in schema.values():
                field_info["percentage"] = (field_info["count"] / total_docs) * 100
            
            return schema
            
        except Exception as e:
            self._last_error = str(e)
            return {}


# Connection pool for managing multiple connections
class ConnectionManager:
    """Manages multiple MongoDB connections."""
    
    def __init__(self):
        self._connections: dict[int, MongoClientWrapper] = {}
        self._active_connection_id: Optional[int] = None
    
    def add_connection(self, connection: Connection) -> MongoClientWrapper:
        """Add a connection to the manager."""
        wrapper = MongoClientWrapper(connection)
        if connection.id:
            self._connections[connection.id] = wrapper
        return wrapper
    
    def get_connection(self, connection_id: int) -> Optional[MongoClientWrapper]:
        """Get a connection by ID."""
        return self._connections.get(connection_id)
    
    def remove_connection(self, connection_id: int):
        """Remove and disconnect a connection."""
        if connection_id in self._connections:
            self._connections[connection_id].disconnect()
            del self._connections[connection_id]
            
            if self._active_connection_id == connection_id:
                self._active_connection_id = None
    
    def set_active_connection(self, connection_id: int):
        """Set the active connection."""
        self._active_connection_id = connection_id
    
    def get_active_connection(self) -> Optional[MongoClientWrapper]:
        """Get the active connection."""
        if self._active_connection_id:
            return self._connections.get(self._active_connection_id)
        return None
    
    def disconnect_all(self):
        """Disconnect all connections."""
        for wrapper in self._connections.values():
            wrapper.disconnect()
        self._connections.clear()
        self._active_connection_id = None


# Global connection manager
_connection_manager: Optional[ConnectionManager] = None


def get_connection_manager() -> ConnectionManager:
    """Get the global connection manager."""
    global _connection_manager
    if _connection_manager is None:
        _connection_manager = ConnectionManager()
    return _connection_manager
