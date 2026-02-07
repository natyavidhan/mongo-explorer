"""Status bar for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional
from datetime import datetime


class StatusBar:
    """Bottom status bar showing connection status and operation info."""
    
    def __init__(self):
        self._window_id: Optional[int] = None
        self._connection_status_id: Optional[int] = None
        self._database_id: Optional[int] = None
        self._collection_id: Optional[int] = None
        self._document_count_id: Optional[int] = None
        self._operation_id: Optional[int] = None
        self._time_id: Optional[int] = None
    
    def create(self, parent: int):
        """Create the status bar as a child of the main window."""
        with dpg.child_window(
            parent=parent,
            autosize_x=True,
            height=28,
            border=False,
            tag="status_bar_window"
        ) as self._window_id:
            with dpg.group(horizontal=True):
                # Connection indicator
                with dpg.group(horizontal=True):
                    dpg.add_text("*", tag="status_connection_indicator", color=(128, 128, 128, 255))
                    dpg.add_text("Disconnected", tag="status_connection_text")
                
                dpg.add_text(" | ")
                
                # Database
                dpg.add_text("DB:", color=(128, 128, 135, 255))
                dpg.add_text("—", tag="status_database")
                
                dpg.add_text(" | ")
                
                # Collection
                dpg.add_text("Collection:", color=(128, 128, 135, 255))
                dpg.add_text("—", tag="status_collection")
                
                dpg.add_text(" | ")
                
                # Document count
                dpg.add_text("Documents:", color=(128, 128, 135, 255))
                dpg.add_text("—", tag="status_doc_count")
                
                # Spacer to push remaining items to the right
                dpg.add_spacer(width=-1)
                
                # Operation status
                dpg.add_text("", tag="status_operation")
                
                dpg.add_text(" | ")
                
                # Time
                dpg.add_text("", tag="status_time")
    
    def set_connected(self, connection_name: str, server_version: str = ""):
        """Update status to show connected state."""
        if dpg.does_item_exist("status_connection_indicator"):
            dpg.configure_item("status_connection_indicator", color=(0, 237, 100, 255))
        
        if dpg.does_item_exist("status_connection_text"):
            text = f"Connected: {connection_name}"
            if server_version:
                text += f" (MongoDB {server_version})"
            dpg.set_value("status_connection_text", text)
    
    def set_disconnected(self):
        """Update status to show disconnected state."""
        if dpg.does_item_exist("status_connection_indicator"):
            dpg.configure_item("status_connection_indicator", color=(128, 128, 128, 255))
        
        if dpg.does_item_exist("status_connection_text"):
            dpg.set_value("status_connection_text", "Disconnected")
        
        self.set_database(None)
        self.set_collection(None)
        self.set_document_count(None)
    
    def set_connecting(self):
        """Update status to show connecting state."""
        if dpg.does_item_exist("status_connection_indicator"):
            dpg.configure_item("status_connection_indicator", color=(230, 180, 30, 255))
        
        if dpg.does_item_exist("status_connection_text"):
            dpg.set_value("status_connection_text", "Connecting...")
    
    def set_error(self, message: str = "Connection Error"):
        """Update status to show error state."""
        if dpg.does_item_exist("status_connection_indicator"):
            dpg.configure_item("status_connection_indicator", color=(220, 60, 60, 255))
        
        if dpg.does_item_exist("status_connection_text"):
            dpg.set_value("status_connection_text", message)
    
    def set_database(self, database: Optional[str]):
        """Update the current database display."""
        if dpg.does_item_exist("status_database"):
            dpg.set_value("status_database", database or "—")
    
    def set_collection(self, collection: Optional[str]):
        """Update the current collection display."""
        if dpg.does_item_exist("status_collection"):
            dpg.set_value("status_collection", collection or "—")
    
    def set_document_count(self, count: Optional[int]):
        """Update the document count display."""
        if dpg.does_item_exist("status_doc_count"):
            if count is None:
                dpg.set_value("status_doc_count", "—")
            else:
                # Format with thousands separator
                dpg.set_value("status_doc_count", f"{count:,}")
    
    def set_operation(self, operation: str, duration_ms: Optional[float] = None):
        """Update the current operation display."""
        if dpg.does_item_exist("status_operation"):
            text = operation
            if duration_ms is not None:
                if duration_ms < 1000:
                    text += f" ({duration_ms:.0f}ms)"
                else:
                    text += f" ({duration_ms / 1000:.2f}s)"
            dpg.set_value("status_operation", text)
    
    def clear_operation(self):
        """Clear the operation status."""
        if dpg.does_item_exist("status_operation"):
            dpg.set_value("status_operation", "")
    
    def update_time(self):
        """Update the current time display."""
        if dpg.does_item_exist("status_time"):
            dpg.set_value("status_time", datetime.now().strftime("%H:%M:%S"))
    
    def update_position(self, viewport_width: int, viewport_height: int):
        """Update status bar position (no-op, status bar is auto-positioned)."""
        # Status bar is positioned by its parent, no manual repositioning needed
        pass
