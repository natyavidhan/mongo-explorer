"""MongoDB Explorer - Main Application Entry Point."""
import dearpygui.dearpygui as dpg
import sys
from typing import Optional, Dict, Any

from db.config_store import get_config_store, ConfigStore
from db.mongo_client import MongoClientWrapper, ConnectionManager
from models.connection import Connection
from utils.threading_utils import get_task_executor
from ui.theme import get_theme_manager, ThemeManager
from ui.menu_bar import MenuBar
from ui.keyboard_handler import KeyboardHandler
from ui.status_bar import StatusBar
from ui.toast import ToastManager, toast_success, toast_error, toast_info
from ui.connection_manager import ConnectionDialog, ConnectionsPanel
from ui.database_tree import DatabaseTree
from ui.document_viewer import DocumentViewer
from ui.query_console import QueryConsole
from ui.tools import IndexManager, SchemaAnalyzer, ServerStats
from ui.import_export import ImportExportManager


class MongoExplorer:
    """Main MongoDB Explorer application."""
    
    def __init__(self):
        """Initialize the MongoDB Explorer application."""
        self.config_store: ConfigStore = get_config_store()
        self.connection_manager = ConnectionManager()
        self.theme_manager: Optional[ThemeManager] = None
        self.toast_manager: Optional[ToastManager] = None
        
        # Current active connection
        self._active_connection_id: Optional[int] = None
        self._active_client: Optional[MongoClientWrapper] = None
        
        # UI Components
        self.menu_bar: Optional[MenuBar] = None
        self.keyboard_handler: Optional[KeyboardHandler] = None
        self.status_bar: Optional[StatusBar] = None
        self.connections_panel: Optional[ConnectionsPanel] = None
        self.database_tree: Optional[DatabaseTree] = None
        self.document_viewer: Optional[DocumentViewer] = None
        self.query_console: Optional[QueryConsole] = None
        
        # Tools
        self.index_manager: Optional[IndexManager] = None
        self.schema_analyzer: Optional[SchemaAnalyzer] = None
        self.server_stats: Optional[ServerStats] = None
        self.import_export: Optional[ImportExportManager] = None
        
        # Floating connection windows
        self._connection_windows: Dict[int, dict] = {}
    
    def run(self):
        """Run the application."""
        # Initialize DearPyGui
        dpg.create_context()
        
        # Configure viewport
        dpg.create_viewport(
            title="MongoDB Explorer",
            width=1400,
            height=900,
            min_width=1000,
            min_height=600
        )
        
        # Enable docking
        dpg.configure_app(docking=True, docking_space=True)
        
        # Initialize theme
        self.theme_manager = get_theme_manager()
        self.theme_manager.initialize()
        
        # Initialize toast manager
        self.toast_manager = ToastManager()
        
        # Build UI
        self._build_ui()
        
        # Setup and show
        dpg.setup_dearpygui()
        dpg.show_viewport()
        
        # Load saved preferences
        self._load_preferences()
        
        # Main loop
        while dpg.is_dearpygui_running():
            # Process async callbacks
            get_task_executor().process_ui_callbacks()
            
            # Update toasts
            self.toast_manager.update()
            
            # Update keyboard handler
            if self.keyboard_handler:
                self.keyboard_handler.update()
            
            # Render frame
            dpg.render_dearpygui_frame()
        
        # Cleanup
        self._cleanup()
        dpg.destroy_context()
    
    def _build_ui(self):
        """Build the main UI layout."""
        # Create menu bar
        self.menu_bar = MenuBar(self)
        
        # Create keyboard handler
        self.keyboard_handler = KeyboardHandler(self)
        
        # Create main window
        with dpg.window(
            tag="main_window",
            no_title_bar=True,
            no_move=True,
            no_resize=True,
            no_collapse=True,
            no_close=True
        ):
            # Register as the docking space
            dpg.set_primary_window("main_window", True)
            
            # Create dockable panels
            self._create_panels()
        
        # Create status bar (viewport level)
        self.status_bar = StatusBar()
        
        # Set viewport resize callback
        dpg.set_viewport_resize_callback(self._on_viewport_resize)
    
    def _create_panels(self):
        """Create the dockable panels."""
        # Connections panel (left sidebar)
        with dpg.child_window(
            tag="connections_panel_container",
            width=250,
            border=True,
            menubar=False
        ):
            dpg.add_text("Connections", color=(200, 200, 200, 255))
            dpg.add_separator()
            
            with dpg.group(horizontal=True):
                new_conn_btn = dpg.add_button(
                    label="+ New Connection",
                    callback=self.show_new_connection_dialog
                )
                dpg.bind_item_theme(new_conn_btn, self.theme_manager.get_button_theme("primary"))
            
            dpg.add_spacer(height=10)
            
            # Connections list
            self.connections_panel = ConnectionsPanel(
                on_connect=self._on_connection_selected,
                on_edit=self._on_edit_connection
            )
            self.connections_panel.create(parent="connections_panel_container")
        
        # Database tree panel (under connections)
        with dpg.child_window(
            tag="database_panel_container",
            width=250,
            border=True
        ):
            dpg.add_text("Databases", color=(200, 200, 200, 255))
            dpg.add_separator()
            
            dpg.add_text(
                "Connect to a server to browse databases",
                tag="no_connection_text",
                color=(128, 128, 135, 255),
                wrap=230
            )
            
            # Database tree (hidden until connected)
            with dpg.group(tag="database_tree_container", show=False):
                pass  # Will be populated when connected
        
        # Main content area (right side)
        with dpg.group(horizontal=True):
            # Left side panels container
            with dpg.group():
                pass  # Panels already added above
            
            # Right side - tabs for documents/query
            with dpg.child_window(
                tag="main_content",
                border=True,
                autosize_x=True,
                autosize_y=True
            ):
                with dpg.tab_bar(tag="main_tabs"):
                    with dpg.tab(label="Documents", tag="documents_tab"):
                        # Document viewer
                        dpg.add_text(
                            "Select a collection from the tree to view documents",
                            tag="no_collection_text",
                            color=(128, 128, 135, 255)
                        )
                        with dpg.group(tag="document_viewer_container", show=False):
                            pass  # Will be populated when collection selected
                    
                    with dpg.tab(label="Query", tag="query_tab"):
                        dpg.add_text(
                            "Connect to a server to use the query console",
                            tag="no_query_text",
                            color=(128, 128, 135, 255)
                        )
                        with dpg.group(tag="query_console_container", show=False):
                            pass  # Will be populated when connected
    
    def _on_viewport_resize(self, sender, app_data):
        """Handle viewport resize."""
        width, height = dpg.get_viewport_width(), dpg.get_viewport_height()
        
        # Update status bar position
        if self.status_bar:
            self.status_bar.update_position(width, height)
    
    def _load_preferences(self):
        """Load saved user preferences."""
        prefs = self.config_store.get_all_preferences()
        
        # Apply theme
        theme = prefs.get("theme", "dark")
        if theme == "light":
            self.theme_manager.apply_light_theme()
        else:
            self.theme_manager.apply_dark_theme()
        
        # Refresh connections list
        if self.connections_panel:
            self.connections_panel.refresh()
    
    def _cleanup(self):
        """Cleanup on exit."""
        # Save preferences
        # self.config_store.set_preference("last_window_size", f"{dpg.get_viewport_width()}x{dpg.get_viewport_height()}")
        
        # Disconnect all connections
        self.connection_manager.disconnect_all()
        
        # Shutdown task executor
        get_task_executor().shutdown()
    
    # Connection handlers
    def show_new_connection_dialog(self):
        """Show the new connection dialog."""
        dialog = ConnectionDialog(
            on_save=self._on_connection_saved,
            on_connect=self._on_connect_from_dialog
        )
        dialog.show()
    
    def _on_connection_saved(self, connection: Connection):
        """Handle connection saved."""
        if self.connections_panel:
            self.connections_panel.refresh()
        toast_success(f"Connection '{connection.name}' saved")
    
    def _on_connect_from_dialog(self, connection: Connection):
        """Handle connect from dialog."""
        self._connect_to_server(connection)
    
    def _on_connection_selected(self, connection: Connection):
        """Handle connection selected from list."""
        self._connect_to_server(connection)
    
    def _on_edit_connection(self, connection: Connection):
        """Handle edit connection."""
        dialog = ConnectionDialog(
            connection=connection,
            on_save=self._on_connection_saved,
            on_connect=self._on_connect_from_dialog
        )
        dialog.show()
    
    def _on_delete_connection(self, connection: Connection):
        """Handle delete connection."""
        # Disconnect if this connection is active
        if self._active_connection_id == connection.id:
            self._disconnect()
        
        self.config_store.delete_connection(connection.id)
        
        if self.connections_panel:
            self.connections_panel.refresh()
        
        toast_info(f"Connection '{connection.name}' deleted")
    
    def _connect_to_server(self, connection: Connection):
        """Connect to a MongoDB server."""
        self.status_bar.set_status("Connecting...", "connecting")
        
        def do_connect():
            client = self.connection_manager.connect(
                connection.id,
                connection.uri,
                connection.name
            )
            # Test connection
            client.list_databases()
            return client
        
        def on_success(client):
            self._active_connection_id = connection.id
            self._active_client = client
            
            self.status_bar.set_connection(connection.name, True)
            self.status_bar.set_status("Connected", "success")
            
            # Initialize tools
            self.index_manager = IndexManager(client)
            self.schema_analyzer = SchemaAnalyzer(client)
            self.server_stats = ServerStats(client)
            self.import_export = ImportExportManager(client)
            
            # Show database tree
            self._show_database_tree(client, connection)
            
            # Show query console
            self._show_query_console(client, connection.id)
            
            toast_success(f"Connected to {connection.name}")
        
        def on_error(error):
            self.status_bar.set_status(f"Connection failed: {str(error)}", "error")
            toast_error(f"Failed to connect: {str(error)}")
        
        get_task_executor().submit(do_connect, on_success=on_success, on_error=on_error)
    
    def _disconnect(self):
        """Disconnect from current server."""
        if self._active_connection_id:
            self.connection_manager.disconnect(self._active_connection_id)
            self._active_connection_id = None
            self._active_client = None
            
            self.status_bar.set_connection(None, False)
            self.status_bar.set_database(None)
            self.status_bar.set_collection(None)
            
            # Hide database tree
            if dpg.does_item_exist("no_connection_text"):
                dpg.configure_item("no_connection_text", show=True)
            if dpg.does_item_exist("database_tree_container"):
                dpg.configure_item("database_tree_container", show=False)
            
            # Hide query console
            if dpg.does_item_exist("no_query_text"):
                dpg.configure_item("no_query_text", show=True)
            if dpg.does_item_exist("query_console_container"):
                dpg.configure_item("query_console_container", show=False)
            
            # Hide document viewer
            if dpg.does_item_exist("no_collection_text"):
                dpg.configure_item("no_collection_text", show=True)
            if dpg.does_item_exist("document_viewer_container"):
                dpg.configure_item("document_viewer_container", show=False)
            
            toast_info("Disconnected")
    
    def _show_database_tree(self, client: MongoClientWrapper, connection: Connection):
        """Show the database tree for a connection."""
        # Hide placeholder
        if dpg.does_item_exist("no_connection_text"):
            dpg.configure_item("no_connection_text", show=False)
        
        # Clear existing tree
        container = "database_tree_container"
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)
            dpg.configure_item(container, show=True)
        
        # Create database tree
        self.database_tree = DatabaseTree(
            client=client,
            connection_id=connection.id,
            on_collection_select=self._on_collection_selected,
            on_refresh=self._on_tree_refresh
        )
        self.database_tree.create(parent=container)
    
    def _show_query_console(self, client: MongoClientWrapper, connection_id: int):
        """Show the query console."""
        # Hide placeholder
        if dpg.does_item_exist("no_query_text"):
            dpg.configure_item("no_query_text", show=False)
        
        # Clear existing console
        container = "query_console_container"
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)
            dpg.configure_item(container, show=True)
        
        # Create query console
        self.query_console = QueryConsole(client, connection_id)
        self.query_console.create(parent=container)
    
    def _on_collection_selected(self, database: str, collection: str):
        """Handle collection selected from tree."""
        if not self._active_client:
            return
        
        self.status_bar.set_database(database)
        self.status_bar.set_collection(collection)
        
        # Hide placeholder
        if dpg.does_item_exist("no_collection_text"):
            dpg.configure_item("no_collection_text", show=False)
        
        # Show document viewer
        container = "document_viewer_container"
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)
            dpg.configure_item(container, show=True)
        
        # Create document viewer
        self.document_viewer = DocumentViewer(
            client=self._active_client,
            on_document_change=lambda: self.database_tree.refresh() if self.database_tree else None
        )
        self.document_viewer.create(parent=container)
        self.document_viewer.load_collection(database, collection)
        
        # Update query console context
        if self.query_console:
            self.query_console.set_context(database, collection)
        
        # Switch to documents tab
        if dpg.does_item_exist("main_tabs"):
            dpg.set_value("main_tabs", "documents_tab")
    
    def _on_tree_refresh(self):
        """Handle tree refresh request."""
        if self.database_tree:
            self.database_tree.refresh()
    
    # Menu handlers
    def on_new_connection(self):
        """Menu: New Connection."""
        self.show_new_connection_dialog()
    
    def on_disconnect(self):
        """Menu: Disconnect."""
        self._disconnect()
    
    def on_refresh(self):
        """Menu: Refresh."""
        if self.database_tree:
            self.database_tree.refresh()
        if self.document_viewer:
            self.document_viewer.refresh()
    
    def on_toggle_theme(self):
        """Menu: Toggle Theme."""
        if self.theme_manager:
            current = self.config_store.get_preference("theme", "dark")
            if current == "dark":
                self.theme_manager.apply_light_theme()
                self.config_store.set_preference("theme", "light")
            else:
                self.theme_manager.apply_dark_theme()
                self.config_store.set_preference("theme", "dark")
    
    def on_show_server_stats(self):
        """Menu: Show Server Stats."""
        if self.server_stats:
            self.server_stats.show()
        else:
            toast_warning("Connect to a server first")
    
    def on_show_shortcuts(self):
        """Menu: Show Keyboard Shortcuts."""
        if self.keyboard_handler:
            self.keyboard_handler.show_shortcuts_dialog()
    
    def on_new_query_tab(self):
        """Keyboard: New Query Tab."""
        if dpg.does_item_exist("main_tabs"):
            dpg.set_value("main_tabs", "query_tab")
    
    def on_execute_query(self):
        """Keyboard: Execute Query."""
        if self.query_console:
            self.query_console.execute_current()
    
    def on_toggle_fullscreen(self):
        """Keyboard: Toggle Fullscreen."""
        # DearPyGui doesn't have direct fullscreen toggle
        pass
    
    def on_export(self):
        """Menu: Export collection."""
        if self.import_export and self.document_viewer:
            db, coll = self.document_viewer.get_current_context()
            if db and coll:
                self.import_export.show_export_dialog(db, coll)
            else:
                toast_warning("Select a collection first")
        else:
            toast_warning("Connect to a server and select a collection first")
    
    def on_import(self):
        """Menu: Import into collection."""
        if self.import_export and self.document_viewer:
            db, coll = self.document_viewer.get_current_context()
            if db and coll:
                self.import_export.show_import_dialog(db, coll)
            else:
                toast_warning("Select a collection first")
        else:
            toast_warning("Connect to a server and select a collection first")
    
    def on_manage_indexes(self):
        """Menu: Manage Indexes."""
        if self.index_manager and self.document_viewer:
            db, coll = self.document_viewer.get_current_context()
            if db and coll:
                self.index_manager.show(db, coll)
            else:
                toast_warning("Select a collection first")
        else:
            toast_warning("Connect to a server and select a collection first")
    
    def on_analyze_schema(self):
        """Menu: Analyze Schema."""
        if self.schema_analyzer and self.document_viewer:
            db, coll = self.document_viewer.get_current_context()
            if db and coll:
                self.schema_analyzer.show(db, coll)
            else:
                toast_warning("Select a collection first")
        else:
            toast_warning("Connect to a server and select a collection first")


def main():
    """Main entry point."""
    app = MongoExplorer()
    app.run()


if __name__ == "__main__":
    main()
