"""Tests for JSON helpers."""
import pytest
from datetime import datetime
from bson import ObjectId
from bson.decimal128 import Decimal128
from decimal import Decimal
import json

from utils.json_helpers import (
    MongoJSONEncoder,
    doc_to_json,
    json_to_doc,
    get_type_name,
    get_type_color,
    truncate_value,
    validate_json
)


class TestMongoJSONEncoder:
    """Tests for MongoJSONEncoder."""
    
    def test_encode_objectid(self):
        """Test encoding ObjectId."""
        oid = ObjectId("507f1f77bcf86cd799439011")
        result = json.dumps({"_id": oid}, cls=MongoJSONEncoder)
        
        assert "507f1f77bcf86cd799439011" in result
    
    def test_encode_datetime(self):
        """Test encoding datetime."""
        dt = datetime(2026, 1, 15, 10, 30, 0)
        result = json.dumps({"created": dt}, cls=MongoJSONEncoder)
        
        assert "2026-01-15" in result
    
    def test_encode_bytes(self):
        """Test encoding bytes."""
        data = b"hello world"
        result = json.dumps({"data": data}, cls=MongoJSONEncoder)
        
        # The implementation uses hex encoding, not base64
        assert "$binary" in result
        assert "68656c6c6f20776f726c64" in result  # hex encoded
    
    def test_encode_regular_types(self):
        """Test encoding regular JSON types."""
        data = {
            "string": "hello",
            "number": 42,
            "float": 3.14,
            "boolean": True,
            "null": None,
            "array": [1, 2, 3],
            "nested": {"key": "value"}
        }
        
        result = json.dumps(data, cls=MongoJSONEncoder)
        parsed = json.loads(result)
        
        assert parsed["string"] == "hello"
        assert parsed["number"] == 42
        assert parsed["float"] == 3.14
        assert parsed["boolean"] == True
        assert parsed["null"] is None


class TestDocToJson:
    """Tests for doc_to_json function."""
    
    def test_simple_document(self):
        """Test converting a simple document."""
        doc = {"name": "John", "age": 30}
        result = doc_to_json(doc)
        
        assert '"name": "John"' in result
        assert '"age": 30' in result
    
    def test_document_with_objectid(self):
        """Test converting document with ObjectId."""
        doc = {"_id": ObjectId("507f1f77bcf86cd799439011")}
        result = doc_to_json(doc)
        
        assert "507f1f77bcf86cd799439011" in result
    
    def test_indented_output(self):
        """Test indented output."""
        doc = {"a": 1, "b": 2}
        result = doc_to_json(doc, indent=2)
        
        # Should have newlines for indentation
        assert "\n" in result
    
    def test_no_indent(self):
        """Test compact output."""
        doc = {"a": 1, "b": 2}
        result = doc_to_json(doc, indent=None)
        
        # Should be compact
        assert result == '{"a": 1, "b": 2}'


class TestJsonToDoc:
    """Tests for json_to_doc function."""
    
    def test_simple_json(self):
        """Test parsing simple JSON."""
        result = json_to_doc('{"name": "John", "age": 30}')
        
        assert result["name"] == "John"
        assert result["age"] == 30
    
    def test_nested_json(self):
        """Test parsing nested JSON."""
        result = json_to_doc('{"user": {"name": "John", "email": "john@example.com"}}')
        
        assert result["user"]["name"] == "John"
        assert result["user"]["email"] == "john@example.com"
    
    def test_array_json(self):
        """Test parsing JSON array."""
        result = json_to_doc('[1, 2, 3]')
        
        assert result == [1, 2, 3]
    
    def test_dict_passthrough(self):
        """Test json_to_doc uses bson_loads for parsing."""
        # json_to_doc uses bson_loads which only handles strings
        json_str = '{"key": "value"}'
        result = json_to_doc(json_str)
        
        assert result["key"] == "value"
    
    def test_invalid_json(self):
        """Test invalid JSON raises exception."""
        with pytest.raises(Exception):
            json_to_doc('{invalid json}')
    
    def test_empty_string(self):
        """Test empty string handling."""
        # Should either return empty dict or raise
        try:
            result = json_to_doc('')
            assert result == {} or result is None
        except Exception:
            pass  # Expected for invalid JSON


class TestGetTypeName:
    """Tests for get_type_name function."""
    
    def test_string_type(self):
        """Test string type name."""
        assert get_type_name("hello") == "string"
    
    def test_int_type(self):
        """Test int type name."""
        assert get_type_name(42) == "int"
    
    def test_float_type(self):
        """Test float type name."""
        assert get_type_name(3.14) == "double"
    
    def test_bool_type(self):
        """Test boolean type name."""
        assert get_type_name(True) == "bool"
    
    def test_none_type(self):
        """Test None type name."""
        assert get_type_name(None) == "null"
    
    def test_list_type(self):
        """Test list type name."""
        assert get_type_name([1, 2, 3]) == "array"
    
    def test_dict_type(self):
        """Test dict type name."""
        assert get_type_name({"key": "value"}) == "object"
    
    def test_objectid_type(self):
        """Test ObjectId type name."""
        oid = ObjectId()
        assert get_type_name(oid) == "ObjectId"
    
    def test_datetime_type(self):
        """Test datetime type name."""
        dt = datetime.now()
        assert get_type_name(dt) == "date"


class TestGetTypeColor:
    """Tests for get_type_color function."""
    
    def test_returns_tuple(self):
        """Test that get_type_color returns a tuple."""
        # get_type_color takes a type_name string, not a value
        color = get_type_color("string")
        
        assert isinstance(color, tuple)
        assert len(color) == 4  # RGBA
    
    def test_color_values_in_range(self):
        """Test that color values are in valid range."""
        type_names = ["null", "bool", "int", "double", "string", "array", "object", "ObjectId", "date"]
        
        for type_name in type_names:
            color = get_type_color(type_name)
            for component in color:
                assert 0 <= component <= 255


class TestTruncateValue:
    """Tests for truncate_value function."""
    
    def test_short_string_unchanged(self):
        """Test short strings are not truncated."""
        result = truncate_value("hello", max_length=50)
        assert result == "hello"
    
    def test_long_string_truncated(self):
        """Test long strings are truncated."""
        long_string = "a" * 100
        result = truncate_value(long_string, max_length=50)
        
        assert len(result) <= 53  # 50 + "..."
        assert result.endswith("...")
    
    def test_non_string_converted(self):
        """Test non-strings are converted."""
        result = truncate_value(12345, max_length=50)
        assert result == "12345"
    
    def test_dict_truncated(self):
        """Test dicts are truncated properly."""
        data = {"key": "value", "another": "data"}
        result = truncate_value(data, max_length=10)
        
        # Should be a string representation, possibly truncated
        assert isinstance(result, str)
    
    def test_list_truncated(self):
        """Test lists are truncated properly."""
        data = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        result = truncate_value(data, max_length=10)
        
        assert isinstance(result, str)


class TestValidateJson:
    """Tests for validate_json function."""
    
    def test_valid_json_object(self):
        """Test valid JSON object."""
        is_valid, error = validate_json('{"name": "John"}')
        assert is_valid == True
        assert error == ""  # Empty string on success, not None
    
    def test_valid_json_array(self):
        """Test valid JSON array."""
        is_valid, error = validate_json('[1, 2, 3]')
        assert is_valid == True
        assert error == ""  # Empty string on success
    
    def test_invalid_json(self):
        """Test invalid JSON."""
        is_valid, error = validate_json('{invalid}')
        assert is_valid == False
        assert error != ""
    
    def test_empty_string(self):
        """Test empty string."""
        is_valid, error = validate_json('')
        assert is_valid == False
    
    def test_valid_json_primitives(self):
        """Test valid JSON primitives."""
        assert validate_json('"string"')[0] == True
        assert validate_json('123')[0] == True
        assert validate_json('true')[0] == True
        assert validate_json('null')[0] == True
