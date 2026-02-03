"""JSON utilities for MongoDB document handling."""
import json
from datetime import datetime
from typing import Any
from bson import ObjectId, Binary, Decimal128, Regex, DBRef, Timestamp
from bson.json_util import dumps as bson_dumps, loads as bson_loads, RELAXED_JSON_OPTIONS


class MongoJSONEncoder(json.JSONEncoder):
    """JSON encoder that handles MongoDB/BSON types."""
    
    def default(self, obj):
        if isinstance(obj, ObjectId):
            return {"$oid": str(obj)}
        if isinstance(obj, datetime):
            return {"$date": obj.isoformat()}
        if isinstance(obj, bytes):
            return {"$binary": obj.hex()}
        if isinstance(obj, Binary):
            return {"$binary": obj.hex(), "$type": str(obj.subtype)}
        if isinstance(obj, Decimal128):
            return {"$numberDecimal": str(obj)}
        if isinstance(obj, Regex):
            return {"$regex": obj.pattern, "$options": obj.flags}
        if isinstance(obj, DBRef):
            return {"$ref": obj.collection, "$id": str(obj.id)}
        if isinstance(obj, Timestamp):
            return {"$timestamp": {"t": obj.time, "i": obj.inc}}
        return super().default(obj)


def doc_to_json(doc: dict, indent: int = 2, sort_keys: bool = False) -> str:
    """Convert a MongoDB document to formatted JSON string."""
    return json.dumps(doc, cls=MongoJSONEncoder, indent=indent, sort_keys=sort_keys, ensure_ascii=False)


def json_to_doc(json_str: str) -> dict:
    """Parse JSON string to MongoDB document (handles extended JSON)."""
    return bson_loads(json_str)


def doc_to_bson_json(doc: dict, indent: int = 2) -> str:
    """Convert document to BSON extended JSON format."""
    return bson_dumps(doc, indent=indent, json_options=RELAXED_JSON_OPTIONS)


def get_type_name(value: Any) -> str:
    """Get a human-readable type name for a value."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "double"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        if "$oid" in value:
            return "ObjectId"
        if "$date" in value:
            return "date"
        if "$binary" in value:
            return "binary"
        if "$numberDecimal" in value:
            return "decimal"
        if "$regex" in value:
            return "regex"
        if "$ref" in value:
            return "DBRef"
        return "object"
    if isinstance(value, ObjectId):
        return "ObjectId"
    if isinstance(value, datetime):
        return "date"
    if isinstance(value, bytes):
        return "binary"
    if isinstance(value, Binary):
        return "binary"
    if isinstance(value, Decimal128):
        return "decimal"
    if isinstance(value, Regex):
        return "regex"
    if isinstance(value, DBRef):
        return "DBRef"
    return type(value).__name__


def get_type_color(type_name: str) -> tuple[int, int, int, int]:
    """Get display color for a BSON type (RGBA)."""
    colors = {
        "null": (128, 128, 128, 255),     # Gray
        "bool": (86, 156, 214, 255),       # Blue
        "int": (181, 206, 168, 255),       # Light green
        "double": (181, 206, 168, 255),    # Light green
        "string": (206, 145, 120, 255),    # Orange/brown
        "array": (220, 220, 170, 255),     # Yellow
        "object": (220, 220, 170, 255),    # Yellow
        "ObjectId": (78, 201, 176, 255),   # Teal
        "date": (197, 134, 192, 255),      # Purple
        "binary": (128, 128, 128, 255),    # Gray
        "decimal": (181, 206, 168, 255),   # Light green
        "regex": (206, 145, 120, 255),     # Orange/brown
        "DBRef": (78, 201, 176, 255),      # Teal
    }
    return colors.get(type_name, (200, 200, 200, 255))


def truncate_value(value: Any, max_length: int = 100) -> str:
    """Truncate a value for display."""
    if isinstance(value, str):
        if len(value) > max_length:
            return value[:max_length - 3] + "..."
        return value
    
    if isinstance(value, (list, dict)):
        json_str = doc_to_json(value, indent=None)
        if len(json_str) > max_length:
            return json_str[:max_length - 3] + "..."
        return json_str
    
    str_val = str(value)
    if len(str_val) > max_length:
        return str_val[:max_length - 3] + "..."
    return str_val


def flatten_doc(doc: dict, parent_key: str = "", sep: str = ".") -> dict:
    """Flatten a nested document for table display."""
    items = []
    for k, v in doc.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict) and not any(k.startswith("$") for k in v.keys()):
            items.extend(flatten_doc(v, new_key, sep).items())
        else:
            items.append((new_key, v))
    return dict(items)


def get_nested_value(doc: dict, path: str, default: Any = None) -> Any:
    """Get a nested value from a document using dot notation."""
    keys = path.split(".")
    value = doc
    
    for key in keys:
        if isinstance(value, dict) and key in value:
            value = value[key]
        elif isinstance(value, list):
            try:
                value = value[int(key)]
            except (ValueError, IndexError):
                return default
        else:
            return default
    
    return value


def set_nested_value(doc: dict, path: str, value: Any) -> dict:
    """Set a nested value in a document using dot notation."""
    keys = path.split(".")
    current = doc
    
    for key in keys[:-1]:
        if key not in current:
            current[key] = {}
        current = current[key]
    
    current[keys[-1]] = value
    return doc


def validate_json(json_str: str) -> tuple[bool, str]:
    """Validate JSON string. Returns (is_valid, error_message)."""
    try:
        json_to_doc(json_str)
        return True, ""
    except json.JSONDecodeError as e:
        return False, f"JSON Error: {e.msg} at line {e.lineno}, column {e.colno}"
    except Exception as e:
        return False, str(e)
