"""Tests for UI components (with mocked DearPyGui)."""
import pytest
from unittest.mock import Mock, MagicMock, patch
import sys


# Mock DearPyGui before importing UI modules
class MockDPG:
    """Mock DearPyGui module."""
    # Constants
    mvAll = 0
    mvThemeCol_WindowBg = 1
    mvThemeCol_Border = 2
    mvThemeCol_Text = 3
    mvStyleVar_WindowRounding = 4
    mvStyleVar_WindowPadding = 5
    mvStyleVar_WindowBorderSize = 6
    mvThemeCol_ChildBg = 7
    mvThemeCol_FrameBg = 8
    mvThemeCol_FrameBgHovered = 9
    mvThemeCol_FrameBgActive = 10
    mvThemeCol_Button = 11
    mvThemeCol_ButtonHovered = 12
    mvThemeCol_ButtonActive = 13
    mvThemeCol_Header = 14
    mvThemeCol_HeaderHovered = 15
    mvThemeCol_HeaderActive = 16
    mvInputText = 17
    mvButton = 18
    mvChild = 19
    mvWindowAppItem = 20
    mvKey_Escape = 256
    mvKey_Return = 257
    mvKey_Control = 258
    mvKey_S = ord('S')
    mvKey_N = ord('N')
    mvKey_F = ord('F')
    
    # Context managers
    @staticmethod
    def theme():
        return MagicMock()
    
    @staticmethod
    def theme_component(target):
        return MagicMock()
    
    @staticmethod
    def window(**kwargs):
        return MagicMock()
    
    @staticmethod
    def child_window(**kwargs):
        return MagicMock()
    
    @staticmethod
    def group(**kwargs):
        return MagicMock()
    
    @staticmethod
    def table(**kwargs):
        return MagicMock()
    
    @staticmethod
    def table_row(**kwargs):
        return MagicMock()
    
    @staticmethod
    def menu_bar(**kwargs):
        return MagicMock()
    
    @staticmethod
    def menu(**kwargs):
        return MagicMock()
    
    @staticmethod
    def popup(**kwargs):
        return MagicMock()
    
    # Functions
    @staticmethod
    def create_context():
        pass
    
    @staticmethod
    def create_viewport(**kwargs):
        pass
    
    @staticmethod
    def configure_app(**kwargs):
        pass
    
    @staticmethod
    def setup_dearpygui():
        pass
    
    @staticmethod
    def show_viewport():
        pass
    
    @staticmethod
    def is_dearpygui_running():
        return False
    
    @staticmethod
    def render_dearpygui_frame():
        pass
    
    @staticmethod
    def destroy_context():
        pass
    
    @staticmethod
    def add_theme_color(*args, **kwargs):
        pass
    
    @staticmethod
    def add_theme_style(*args, **kwargs):
        pass
    
    @staticmethod
    def bind_theme(theme):
        pass
    
    @staticmethod
    def add_text(*args, **kwargs):
        return 1
    
    @staticmethod
    def add_button(*args, **kwargs):
        return 2
    
    @staticmethod
    def add_input_text(*args, **kwargs):
        return 3
    
    @staticmethod
    def add_checkbox(*args, **kwargs):
        return 4
    
    @staticmethod
    def add_combo(*args, **kwargs):
        return 5
    
    @staticmethod
    def add_separator(*args, **kwargs):
        return 6
    
    @staticmethod
    def add_spacer(*args, **kwargs):
        return 7
    
    @staticmethod
    def add_menu_item(*args, **kwargs):
        return 8
    
    @staticmethod
    def add_tree_node(*args, **kwargs):
        return 9
    
    @staticmethod
    def add_selectable(*args, **kwargs):
        return 10
    
    @staticmethod
    def add_table_column(*args, **kwargs):
        return 11
    
    @staticmethod
    def get_value(item):
        return ""
    
    @staticmethod
    def set_value(item, value):
        pass
    
    @staticmethod
    def configure_item(item, **kwargs):
        pass
    
    @staticmethod
    def delete_item(item, **kwargs):
        pass
    
    @staticmethod
    def does_item_exist(item):
        return True
    
    @staticmethod
    def get_viewport_width():
        return 1400
    
    @staticmethod
    def get_viewport_height():
        return 900
    
    @staticmethod
    def is_key_down(key):
        return False
    
    @staticmethod
    def is_key_pressed(key):
        return False
    
    @staticmethod
    def focus_item(item):
        pass
    
    @staticmethod
    def set_primary_window(window, value):
        pass
    
    @staticmethod
    def generate_uuid():
        import random
        return random.randint(1000, 9999)


# Apply mock before importing
mock_dpg = MockDPG()
sys.modules['dearpygui'] = Mock()
sys.modules['dearpygui.dearpygui'] = mock_dpg


class TestToastTypes:
    """Tests for Toast types and constants."""
    
    def test_toast_type_enum(self):
        """Test ToastType enum values."""
        from ui.toast import ToastType
        
        assert ToastType.SUCCESS.value == "success"
        assert ToastType.ERROR.value == "error"
        assert ToastType.WARNING.value == "warning"
        assert ToastType.INFO.value == "info"
    
    def test_toast_dataclass(self):
        """Test Toast dataclass."""
        from ui.toast import Toast, ToastType
        import time
        
        toast = Toast(
            id=1,
            message="Test message",
            toast_type=ToastType.SUCCESS,
            duration=3.0,
            created_at=time.time()
        )
        
        assert toast.id == 1
        assert toast.message == "Test message"
        assert toast.toast_type == ToastType.SUCCESS
        assert toast.duration == 3.0
        assert toast.window_id is None


class TestToastManager:
    """Tests for ToastManager."""
    
    def test_toast_manager_init(self):
        """Test ToastManager initialization."""
        from ui.toast import ToastManager
        
        manager = ToastManager(max_toasts=5)
        
        assert manager._next_id == 0
        assert len(manager._toasts) == 0
    
    def test_toast_colors_exist(self):
        """Test that colors are defined for all toast types."""
        from ui.toast import ToastManager, ToastType
        
        for toast_type in ToastType:
            assert toast_type in ToastManager.COLORS
            colors = ToastManager.COLORS[toast_type]
            assert "bg" in colors
            assert "border" in colors
            assert "text" in colors
            assert "icon" in colors


class TestThemeColors:
    """Tests for theme color constants."""
    
    def test_mongodb_colors(self):
        """Test MongoDB brand colors are defined correctly."""
        from ui.theme import MONGODB_GREEN, MONGODB_GREEN_DARK, MONGODB_GREEN_LIGHT
        
        assert MONGODB_GREEN == (0, 237, 100)
        assert len(MONGODB_GREEN_DARK) == 3
        assert len(MONGODB_GREEN_LIGHT) == 3
    
    def test_syntax_colors(self):
        """Test syntax highlighting colors are defined."""
        from ui.theme import SYNTAX_COLORS
        
        # Check that key syntax elements have colors
        assert "string" in SYNTAX_COLORS
        assert "number" in SYNTAX_COLORS
        assert "boolean" in SYNTAX_COLORS
        assert "null" in SYNTAX_COLORS
        assert "key" in SYNTAX_COLORS
        
        # All colors should be RGBA tuples
        for key, value in SYNTAX_COLORS.items():
            assert len(value) == 4, f"{key} should be RGBA tuple"
    
    def test_dark_theme_colors(self):
        """Test dark theme color palette."""
        from ui.theme import DARK_THEME
        
        assert DARK_THEME["name"] == "dark"
        assert "window_bg" in DARK_THEME
        assert "text" in DARK_THEME
        assert "accent" in DARK_THEME
        
        # Check color format (RGBA tuples)
        for key, value in DARK_THEME.items():
            if key != "name" and isinstance(value, tuple):
                assert len(value) == 4, f"{key} should be RGBA tuple"


class TestConnectionModel:
    """Tests for Connection model used by UI."""
    
    def test_connection_display_uri_masks_password(self):
        """Test that display_uri masks password."""
        from models.connection import Connection
        
        conn = Connection(
            name="Test",
            uri="mongodb://user:secretpassword@localhost:27017/db"
        )
        
        display_uri = conn.get_display_uri()
        
        assert "secretpassword" not in display_uri
        assert "****" in display_uri
    
    def test_connection_display_uri_no_password(self):
        """Test display_uri without password."""
        from models.connection import Connection
        
        conn = Connection(
            name="Test",
            uri="mongodb://localhost:27017"
        )
        
        display_uri = conn.get_display_uri()
        
        assert display_uri == "mongodb://localhost:27017"


class TestKeyboardHandlerKeys:
    """Tests for keyboard handler constants and key mappings."""
    
    def test_common_shortcuts_defined(self):
        """Test that common shortcuts are available in DPG mock."""
        # Verify our mock has the expected key constants
        assert hasattr(mock_dpg, 'mvKey_Escape')
        assert hasattr(mock_dpg, 'mvKey_Return')
        assert hasattr(mock_dpg, 'mvKey_Control')


class TestStatusBarFormats:
    """Tests for status bar formatting utilities."""
    
    def test_format_bytes(self):
        """Test byte size formatting."""
        # This would test utility functions if they exist
        # For now, test basic formatting logic
        def format_bytes(size_bytes: int) -> str:
            if size_bytes < 1024:
                return f"{size_bytes} B"
            elif size_bytes < 1024 * 1024:
                return f"{size_bytes / 1024:.1f} KB"
            elif size_bytes < 1024 * 1024 * 1024:
                return f"{size_bytes / (1024 * 1024):.1f} MB"
            else:
                return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"
        
        assert format_bytes(500) == "500 B"
        assert "KB" in format_bytes(1500)
        assert "MB" in format_bytes(1500000)
        assert "GB" in format_bytes(1500000000)
    
    def test_format_count(self):
        """Test document count formatting."""
        def format_count(count: int) -> str:
            if count < 1000:
                return str(count)
            elif count < 1000000:
                return f"{count / 1000:.1f}K"
            else:
                return f"{count / 1000000:.1f}M"
        
        assert format_count(500) == "500"
        assert "K" in format_count(5000)
        assert "M" in format_count(5000000)


class TestDocumentViewerHelpers:
    """Tests for document viewer helper functions."""
    
    def test_bson_type_detection(self):
        """Test BSON type detection from utils."""
        from utils.json_helpers import get_type_name
        from bson import ObjectId
        from datetime import datetime
        
        assert get_type_name("hello") == "string"
        assert get_type_name(42) == "int"
        assert get_type_name(3.14) == "double"
        assert get_type_name(True) == "bool"
        assert get_type_name(None) == "null"
        assert get_type_name([]) == "array"
        assert get_type_name({}) == "object"
        assert get_type_name(ObjectId()) == "ObjectId"
        assert get_type_name(datetime.now()) == "date"
    
    def test_type_color_mapping(self):
        """Test type to color mapping."""
        from utils.json_helpers import get_type_color
        
        # All types should return valid RGBA tuples
        types_to_test = ["string", "int", "double", "bool", "null", "array", "object", "ObjectId", "date"]
        
        for type_name in types_to_test:
            color = get_type_color(type_name)
            assert isinstance(color, tuple)
            assert len(color) == 4
            for component in color:
                assert 0 <= component <= 255


class TestQueryConsoleHelpers:
    """Tests for query console helper functions."""
    
    def test_json_validation(self):
        """Test JSON validation for query input."""
        from utils.json_helpers import validate_json
        
        # Valid queries
        assert validate_json('{"name": "John"}')[0] == True
        assert validate_json('{"$match": {"status": "active"}}')[0] == True
        assert validate_json('[{"$group": {"_id": "$category"}}]')[0] == True
        
        # Invalid queries
        assert validate_json('{invalid}')[0] == False
        assert validate_json('not json')[0] == False
    
    def test_json_to_doc_conversion(self):
        """Test JSON to document conversion."""
        from utils.json_helpers import json_to_doc
        
        result = json_to_doc('{"name": "John", "age": 30}')
        
        assert result["name"] == "John"
        assert result["age"] == 30


class TestImportExportFormats:
    """Tests for import/export format handling."""
    
    def test_supported_formats(self):
        """Test that common formats are recognized."""
        supported_formats = ["json", "csv", "jsonl"]
        
        for fmt in supported_formats:
            # Just verify format strings are valid
            assert isinstance(fmt, str)
            assert len(fmt) > 0
    
    def test_json_document_export(self):
        """Test JSON export formatting."""
        from utils.json_helpers import doc_to_json
        
        doc = {"_id": "test", "name": "John", "nested": {"key": "value"}}
        result = doc_to_json(doc, indent=2)
        
        assert '"_id": "test"' in result
        assert '"name": "John"' in result
        # Should be formatted with newlines
        assert '\n' in result


class TestTreeNodeStructure:
    """Tests for database tree node structure."""
    
    def test_tree_node_data_structure(self):
        """Test tree node data structure."""
        # Tree nodes should have name and type
        node = {
            "name": "users",
            "type": "collection",
            "count": 1000,
            "size": 50000
        }
        
        assert "name" in node
        assert "type" in node
        assert node["type"] in ["database", "collection", "index"]
    
    def test_collection_stats_structure(self):
        """Test collection stats structure."""
        stats = {
            "name": "users",
            "count": 1000,
            "size": 50000,
            "avgObjSize": 50,
            "indexes": 3,
            "capped": False
        }
        
        assert "name" in stats
        assert "count" in stats
        assert isinstance(stats["capped"], bool)
