"""MongoDB Explorer - Main Application Entry Point."""
import re
import dearpygui.dearpygui as dpg
from typing import Optional, Dict, Any

from db.config_store import get_config_store, ConfigStore
from db.mongo_client import MongoClientWrapper, ConnectionManager
from models.connection import Connection
from utils.threading_utils import get_task_executor
from ui.theme import get_theme_manager, ThemeManager, MONGODB_GREEN
from ui.menu_bar import MenuBar
from ui.keyboard_handler import KeyboardHandler
from ui.status_bar import StatusBar
from ui.toast import ToastManager, toast_success, toast_error, toast_info, toast_warning
from ui.connection_manager import ConnectionDialog
from ui.database_tree import DatabaseTree
from ui.document_viewer import DocumentViewer
from ui.query_console import QueryConsole
from ui.tools import IndexManager, SchemaAnalyzer, ServerStats
from ui.import_export import ImportExportManager


class MongoExplorer:
    """Main MongoDB Explorer application."""

    def __init__(self):
        self.config_store: ConfigStore = get_config_store()
        self.connection_manager = ConnectionManager()
        self.theme_manager: Optional[ThemeManager] = None
        self.toast_manager: Optional[ToastManager] = None

        # Active connection state
        self._active_connection_id: Optional[int] = None
        self._active_client: Optional[MongoClientWrapper] = None
        self._active_connection: Optional[Connection] = None

        # UI components
        self.menu_bar: Optional[MenuBar] = None
        self.keyboard_handler: Optional[KeyboardHandler] = None
        self.status_bar: Optional[StatusBar] = None
        self.database_tree: Optional[DatabaseTree] = None
        self.document_viewer: Optional[DocumentViewer] = None
        self.query_console: Optional[QueryConsole] = None

        # Tools
        self.index_manager: Optional[IndexManager] = None
        self.schema_analyzer: Optional[SchemaAnalyzer] = None
        self.server_stats: Optional[ServerStats] = None
        self.import_export: Optional[ImportExportManager] = None

    # ================================================================
    #  APPLICATION LIFECYCLE
    # ================================================================

    def run(self):
        """Run the application."""
        dpg.create_context()

        dpg.create_viewport(
            title="MongoDB Explorer",
            width=1400,
            height=900,
            min_width=1000,
            min_height=600,
        )

        # NO docking_space — we manage layout ourselves
        dpg.configure_app(docking=True, docking_space=False)

        # Theme and toast
        self.theme_manager = get_theme_manager()
        self.theme_manager.initialize()
        self.toast_manager = ToastManager()

        # Build UI
        self._build_ui()

        dpg.setup_dearpygui()
        dpg.show_viewport()

        # Post-show init
        self._load_preferences()
        self._refresh_saved_connections()
        self._populate_welcome_recent()

        # Main loop
        while dpg.is_dearpygui_running():
            get_task_executor().process_ui_callbacks()
            self.toast_manager.update()
            if self.keyboard_handler:
                self.keyboard_handler.update()
            dpg.render_dearpygui_frame()

        self._cleanup()
        dpg.destroy_context()

    def _cleanup(self):
        self.connection_manager.disconnect_all()
        get_task_executor().shutdown()

    # ================================================================
    #  BUILD UI
    # ================================================================

    def _build_ui(self):
        """Build the entire UI layout."""
        # Keyboard handler (viewport-level)
        self.keyboard_handler = KeyboardHandler(self)

        with dpg.window(
            tag="main_window",
            no_title_bar=True,
            no_move=True,
            no_resize=True,
            no_collapse=True,
            no_close=True,
        ):
            dpg.set_primary_window("main_window", True)

            # Menu bar inside the window so it doesn't overlap
            self.menu_bar = MenuBar(self)
            self.menu_bar.create(parent="main_window")

            # ── TOP-LEVEL HORIZONTAL SPLIT: sidebar | content ──
            with dpg.group(horizontal=True, tag="app_layout"):
                self._build_sidebar()
                self._build_content_area()

        # Status bar (at bottom of primary window)
        self.status_bar = StatusBar()
        self.status_bar.create(parent="main_window")

        dpg.set_viewport_resize_callback(self._on_viewport_resize)

    # ----------------------------------------------------------------
    #  SIDEBAR  (300 px, left)
    # ----------------------------------------------------------------

    def _build_sidebar(self):
        with dpg.child_window(tag="sidebar", width=300, border=True):

            # ── NEW CONNECTION BUTTON ──
            new_btn = dpg.add_button(
                label="  +  New Connection",
                width=-1,
                height=38,
                callback=self.show_new_connection_dialog,
            )
            dpg.bind_item_theme(new_btn, self.theme_manager.get_button_theme("primary"))

            dpg.add_spacer(height=8)

            # ── QUICK CONNECT ──
            dpg.add_text("Quick Connect", color=(180, 180, 185, 255))
            dpg.add_spacer(height=3)
            with dpg.group(horizontal=True):
                dpg.add_input_text(
                    tag="quick_connect_uri",
                    hint="mongodb://localhost:27017",
                    width=-45,
                    on_enter=True,
                    callback=lambda s, a: self._quick_connect(),
                )
                go_btn = dpg.add_button(
                    label="Go", width=40, height=25, callback=self._quick_connect
                )
                dpg.bind_item_theme(go_btn, self.theme_manager.get_button_theme("primary"))

            dpg.add_spacer(height=8)
            dpg.add_separator()
            dpg.add_spacer(height=5)

            # ── ACTIVE CONNECTION BANNER (hidden until connected) ──
            with dpg.group(tag="conn_banner", show=False):
                with dpg.child_window(height=52, border=True, tag="conn_banner_box"):
                    with dpg.group(horizontal=True):
                        dpg.add_text(
                            "*", tag="conn_banner_dot", color=(0, 237, 100, 255)
                        )
                        dpg.add_spacer(width=4)
                        with dpg.group():
                            dpg.add_text(
                                "Connected",
                                tag="conn_banner_status",
                                color=(0, 237, 100, 255),
                            )
                            dpg.add_text(
                                "", tag="conn_banner_name", color=(160, 160, 165, 255)
                            )
                        dpg.add_spacer(width=-1)
                        disc_btn = dpg.add_button(
                            label="Disconnect",
                            callback=self._disconnect,
                            small=True,
                        )
                        dpg.bind_item_theme(
                            disc_btn, self.theme_manager.get_button_theme("danger")
                        )
                dpg.add_spacer(height=5)
                dpg.add_separator()
                dpg.add_spacer(height=5)

            # ── SAVED CONNECTIONS ──
            with dpg.collapsing_header(
                label="Saved Connections", default_open=True, tag="saved_conns_header"
            ):
                with dpg.child_window(
                    tag="saved_conns_list",
                    height=160,
                    border=False,
                    autosize_x=True,
                ):
                    dpg.add_text(
                        "No saved connections",
                        color=(128, 128, 135, 255),
                        tag="no_saved_conns",
                    )

            dpg.add_spacer(height=3)
            dpg.add_separator()
            dpg.add_spacer(height=3)

            # ── DATABASE BROWSER (visible when connected) ──
            with dpg.group(tag="db_browser_section", show=False):
                with dpg.child_window(
                    tag="db_tree_area",
                    autosize_x=True,
                    autosize_y=True,
                    border=False,
                ):
                    pass  # DatabaseTree renders here

            # ── DATABASE EMPTY STATE (visible when not connected) ──
            with dpg.group(tag="db_browser_empty"):
                dpg.add_spacer(height=10)
                dpg.add_text("Databases", color=(200, 200, 200, 255))
                dpg.add_separator()
                dpg.add_spacer(height=5)
                dpg.add_text(
                    "Connect to a server to browse databases and collections.",
                    color=(128, 128, 135, 255),
                    wrap=270,
                )

    # ----------------------------------------------------------------
    #  CONTENT AREA  (fills remaining width)
    # ----------------------------------------------------------------

    def _build_content_area(self):
        with dpg.child_window(
            tag="main_content", border=False, autosize_x=True, autosize_y=True
        ):
            # ── WELCOME SCREEN (visible when not connected) ──
            with dpg.group(tag="welcome_screen"):
                dpg.add_spacer(height=60)

                with dpg.group(horizontal=True):
                    dpg.add_spacer(width=50)
                    with dpg.group():
                        dpg.add_text(
                            "MongoDB Explorer", color=(0, 237, 100, 255)
                        )
                        dpg.add_spacer(height=8)
                        dpg.add_text(
                            "A modern client for exploring and managing your MongoDB databases.",
                            color=(160, 160, 165, 255),
                            wrap=600,
                        )

                dpg.add_spacer(height=40)

                # Getting started
                with dpg.group(horizontal=True):
                    dpg.add_spacer(width=50)
                    with dpg.group():
                        dpg.add_text("Get Started", color=(220, 220, 225, 255))
                        dpg.add_separator()
                        dpg.add_spacer(height=8)

                        steps = [
                            "Enter a MongoDB URI in 'Quick Connect' on the left — or click '+ New Connection'.",
                            "Browse your databases and collections in the sidebar tree.",
                            "Click any collection to view, edit, and query documents.",
                        ]
                        for i, step in enumerate(steps, 1):
                            with dpg.group(horizontal=True):
                                dpg.add_text(
                                    str(i), color=(0, 237, 100, 255)
                                )
                                dpg.add_spacer(width=8)
                                dpg.add_text(step, wrap=550)
                            dpg.add_spacer(height=6)

                dpg.add_spacer(height=30)

                # Recent connections
                with dpg.group(horizontal=True):
                    dpg.add_spacer(width=50)
                    with dpg.group():
                        dpg.add_text(
                            "Recent Connections", color=(220, 220, 225, 255)
                        )
                        dpg.add_separator()
                        dpg.add_spacer(height=5)
                        with dpg.group(tag="welcome_recent_connections"):
                            dpg.add_text(
                                "No recent connections",
                                color=(128, 128, 135, 255),
                                tag="no_recent_text",
                            )

                dpg.add_spacer(height=30)

                # Keyboard shortcuts
                with dpg.group(horizontal=True):
                    dpg.add_spacer(width=50)
                    with dpg.group():
                        dpg.add_text(
                            "Keyboard Shortcuts", color=(220, 220, 225, 255)
                        )
                        dpg.add_separator()
                        dpg.add_spacer(height=5)
                        for key, desc in [
                            ("Ctrl+N", "New Connection"),
                            ("F5", "Refresh"),
                            ("Ctrl+Enter", "Execute Query"),
                            ("F1", "All Shortcuts"),
                        ]:
                            with dpg.group(horizontal=True):
                                dpg.add_text(key, color=(0, 237, 100, 255))
                                dpg.add_spacer(width=20)
                                dpg.add_text(desc, color=(160, 160, 165, 255))

            # ── CONNECTED CONTENT (hidden until connected) ──
            with dpg.group(tag="connected_content", show=False):

                with dpg.tab_bar(tag="content_tabs"):

                    # ── DOCUMENTS TAB ──
                    with dpg.tab(label="   Documents   ", tag="documents_tab"):
                        with dpg.child_window(
                            autosize_x=True, autosize_y=True, border=False
                        ):
                            # Hint shown until a collection is selected
                            with dpg.group(tag="select_collection_hint"):
                                dpg.add_spacer(height=60)
                                with dpg.group(horizontal=True):
                                    dpg.add_spacer(width=50)
                                    with dpg.group():
                                        dpg.add_text(
                                            "Connected!",
                                            color=(0, 237, 100, 255),
                                        )
                                        dpg.add_spacer(height=8)
                                        dpg.add_text(
                                            "Select a collection from the database tree on the left to view documents.",
                                            color=(160, 160, 165, 255),
                                            wrap=550,
                                        )
                                        dpg.add_spacer(height=20)
                                        dpg.add_text(
                                            "Or switch to the Query Console tab to run queries directly.",
                                            color=(130, 130, 140, 255),
                                        )

                            # Document viewer area
                            with dpg.group(
                                tag="document_viewer_container", show=False
                            ):
                                pass

                    # ── QUERY CONSOLE TAB ──
                    with dpg.tab(label="   Query Console   ", tag="query_tab"):
                        with dpg.child_window(
                            tag="query_console_wrapper",
                            autosize_x=True,
                            autosize_y=True,
                            border=False,
                        ):
                            with dpg.group(tag="query_console_container"):
                                dpg.add_text(
                                    "Query console will appear here when connected.",
                                    color=(128, 128, 135, 255),
                                )

    # ================================================================
    #  CONNECTIONS — Quick Connect & Saved List
    # ================================================================

    def _quick_connect(self):
        """Create a connection from the Quick Connect URI and connect."""
        uri = dpg.get_value("quick_connect_uri").strip()
        if not uri:
            uri = "mongodb://localhost:27017"

        connection = Connection(name=self._name_from_uri(uri), uri=uri)

        store = get_config_store()
        connection.id = store.save_connection(connection)

        self._refresh_saved_connections()
        self._connect_to_server(connection)

    @staticmethod
    def _name_from_uri(uri: str) -> str:
        """Derive a short display name from a MongoDB URI."""
        m = re.search(r"@([^/:?]+)", uri)
        if m:
            return m.group(1)
        m = re.search(r"://([^/:?]+)", uri)
        if m:
            host = m.group(1)
            return "localhost" if host in ("localhost", "127.0.0.1") else host
        return "MongoDB Server"

    def _refresh_saved_connections(self):
        """Re-render the saved-connections list in the sidebar."""
        container = "saved_conns_list"
        if not dpg.does_item_exist(container):
            return

        dpg.delete_item(container, children_only=True)
        connections = self.config_store.get_all_connections()

        if not connections:
            dpg.add_text(
                "No saved connections",
                parent=container,
                color=(128, 128, 135, 255),
            )
            dpg.add_spacer(parent=container, height=3)
            dpg.add_text(
                "Click '+ New Connection' above",
                parent=container,
                color=(100, 100, 110, 255),
            )
            return

        for conn in connections:
            self._render_saved_connection(conn, container)

    def _render_saved_connection(self, connection: Connection, parent):
        """Render one row in the saved-connections list."""
        is_active = self._active_connection_id == connection.id

        with dpg.group(horizontal=True, parent=parent):
            dot_color = (
                (0, 237, 100, 255) if is_active else (*connection.color, 255)
            )
            dpg.add_text("*", color=dot_color)
            dpg.add_spacer(width=5)

            label = connection.name
            if is_active:
                label += "  (active)"

            dpg.add_selectable(
                label=label,
                width=-55,
                callback=lambda s, a, u: self._on_connection_selected(u),
                user_data=connection,
            )

            edit_btn = dpg.add_button(
                label="E",
                width=24,
                callback=lambda s, a, u: self._on_edit_connection(u),
                user_data=connection,
                small=True,
            )
            with dpg.tooltip(edit_btn):
                dpg.add_text("Edit")

            del_btn = dpg.add_button(
                label="X",
                width=24,
                callback=lambda s, a, u: self._on_delete_connection(u),
                user_data=connection,
                small=True,
            )
            with dpg.tooltip(del_btn):
                dpg.add_text("Delete")

    def _populate_welcome_recent(self):
        """Show clickable recent connections on the welcome screen."""
        container = "welcome_recent_connections"
        if not dpg.does_item_exist(container):
            return

        dpg.delete_item(container, children_only=True)
        connections = self.config_store.get_all_connections()
        recent = connections[:5]

        if not recent:
            dpg.add_text(
                "No recent connections — they will appear here after you create one.",
                parent=container,
                color=(128, 128, 135, 255),
                wrap=500,
            )
            return

        for conn in recent:
            with dpg.group(horizontal=True, parent=container):
                dpg.add_text("*", color=(*conn.color, 255))
                dpg.add_spacer(width=8)
                btn = dpg.add_button(
                    label=f"{conn.name}  —  {conn.get_display_uri()}",
                    callback=lambda s, a, u: self._on_connection_selected(u),
                    user_data=conn,
                )
                dpg.bind_item_theme(
                    btn, self.theme_manager.get_button_theme("ghost")
                )
            dpg.add_spacer(parent=container, height=2)

    # ================================================================
    #  CONNECTION HANDLERS
    # ================================================================

    def show_new_connection_dialog(self):
        dialog = ConnectionDialog(
            on_save=self._on_connection_saved,
            on_connect=self._on_connect_from_dialog,
        )
        dialog.show()

    def _on_connection_saved(self, connection: Connection):
        self._refresh_saved_connections()
        self._populate_welcome_recent()

    def _on_connect_from_dialog(self, connection: Connection):
        self._connect_to_server(connection)

    def _on_connection_selected(self, connection: Connection):
        if self._active_connection_id == connection.id:
            toast_info(f"Already connected to {connection.name}")
            return
        # Disconnect existing connection first
        if self._active_connection_id:
            self.connection_manager.remove_connection(self._active_connection_id)
        self._connect_to_server(connection)

    def _on_edit_connection(self, connection: Connection):
        dialog = ConnectionDialog(
            connection=connection,
            on_save=self._on_connection_saved,
            on_connect=self._on_connect_from_dialog,
        )
        dialog.show()

    def _on_delete_connection(self, connection: Connection):
        if self._active_connection_id == connection.id:
            self._disconnect()
        self.config_store.delete_connection(connection.id)
        self._refresh_saved_connections()
        self._populate_welcome_recent()
        toast_info(f"Connection '{connection.name}' deleted")

    # ================================================================
    #  CONNECT / DISCONNECT
    # ================================================================

    def _connect_to_server(self, connection: Connection):
        """Connect to a MongoDB server with full UI feedback."""

        # Immediate visual feedback
        self.status_bar.set_connecting()

        # Show the banner in "connecting" state
        if dpg.does_item_exist("conn_banner"):
            dpg.configure_item("conn_banner", show=True)
        if dpg.does_item_exist("conn_banner_status"):
            dpg.set_value("conn_banner_status", "Connecting…")
            dpg.configure_item("conn_banner_status", color=(230, 180, 30, 255))
        if dpg.does_item_exist("conn_banner_dot"):
            dpg.configure_item("conn_banner_dot", color=(230, 180, 30, 255))
        if dpg.does_item_exist("conn_banner_name"):
            dpg.set_value("conn_banner_name", connection.name)

        def do_connect():
            wrapper = self.connection_manager.add_connection(connection)
            ok = wrapper.connect()
            if not ok:
                raise Exception(wrapper.last_error or "Connection failed")
            self.connection_manager.set_active_connection(connection.id)
            wrapper.list_databases()  # verify
            return wrapper

        def on_success(client):
            self._active_connection_id = connection.id
            self._active_client = client
            self._active_connection = connection

            # Status bar
            self.status_bar.set_connected(connection.name)

            # Sidebar banner → green
            if dpg.does_item_exist("conn_banner_status"):
                dpg.set_value("conn_banner_status", "Connected")
                dpg.configure_item(
                    "conn_banner_status", color=(0, 237, 100, 255)
                )
            if dpg.does_item_exist("conn_banner_dot"):
                dpg.configure_item("conn_banner_dot", color=(0, 237, 100, 255))
            if dpg.does_item_exist("conn_banner_name"):
                dpg.set_value("conn_banner_name", connection.name)

            # Initialise tools
            self.index_manager = IndexManager(client)
            self.schema_analyzer = SchemaAnalyzer(client)
            self.server_stats = ServerStats(client)
            self.import_export = ImportExportManager(client)

            # Show database tree
            self._show_database_tree(client)

            # Show query console
            self._show_query_console(client, connection.id)

            # Toggle welcome → connected content
            if dpg.does_item_exist("welcome_screen"):
                dpg.configure_item("welcome_screen", show=False)
            if dpg.does_item_exist("connected_content"):
                dpg.configure_item("connected_content", show=True)
            if dpg.does_item_exist("select_collection_hint"):
                dpg.configure_item("select_collection_hint", show=True)

            # Sidebar: show tree, hide empty state
            if dpg.does_item_exist("db_browser_empty"):
                dpg.configure_item("db_browser_empty", show=False)
            if dpg.does_item_exist("db_browser_section"):
                dpg.configure_item("db_browser_section", show=True)

            self._refresh_saved_connections()
            toast_success(f"Connected to {connection.name}")

        def on_error(error):
            self.status_bar.set_error("Connection failed")

            # Sidebar banner → red
            if dpg.does_item_exist("conn_banner_status"):
                dpg.set_value("conn_banner_status", "Connection Failed")
                dpg.configure_item(
                    "conn_banner_status", color=(220, 60, 60, 255)
                )
            if dpg.does_item_exist("conn_banner_dot"):
                dpg.configure_item("conn_banner_dot", color=(220, 60, 60, 255))
            if dpg.does_item_exist("conn_banner_name"):
                dpg.set_value("conn_banner_name", str(error))

            toast_error(f"Failed to connect: {error}")

        get_task_executor().submit(
            do_connect, on_success=on_success, on_error=on_error
        )

    def _disconnect(self):
        """Disconnect from the current server."""
        if not self._active_connection_id:
            return

        self.connection_manager.remove_connection(self._active_connection_id)
        self._active_connection_id = None
        self._active_client = None
        self._active_connection = None

        self.status_bar.set_disconnected()

        # Hide banner
        if dpg.does_item_exist("conn_banner"):
            dpg.configure_item("conn_banner", show=False)

        # Welcome ↔ connected content
        if dpg.does_item_exist("welcome_screen"):
            dpg.configure_item("welcome_screen", show=True)
        if dpg.does_item_exist("connected_content"):
            dpg.configure_item("connected_content", show=False)

        # Database section
        if dpg.does_item_exist("db_browser_section"):
            dpg.configure_item("db_browser_section", show=False)
        if dpg.does_item_exist("db_browser_empty"):
            dpg.configure_item("db_browser_empty", show=True)

        # Clear document viewer / query console
        for tag in ("document_viewer_container", "query_console_container"):
            if dpg.does_item_exist(tag):
                dpg.delete_item(tag, children_only=True)

        self.document_viewer = None

        # Show the hint again on documents tab
        if dpg.does_item_exist("select_collection_hint"):
            dpg.configure_item("select_collection_hint", show=True)

        self._refresh_saved_connections()
        toast_info("Disconnected")

    # ================================================================
    #  DATABASE TREE / DOCUMENTS / QUERY CONSOLE
    # ================================================================

    def _show_database_tree(self, client: MongoClientWrapper):
        container = "db_tree_area"
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)

        self.database_tree = DatabaseTree(
            client=client,
            on_collection_select=self._on_collection_selected,
            on_database_select=self._on_database_selected,
        )
        self.database_tree.create(parent=container)

    def _show_query_console(self, client: MongoClientWrapper, connection_id: int):
        container = "query_console_container"
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)

        self.query_console = QueryConsole(client, connection_id)
        self.query_console.create(parent=container)

    def _on_collection_selected(self, database: str, collection: str):
        if not self._active_client:
            return

        self.status_bar.set_database(database)
        self.status_bar.set_collection(collection)

        # Hide the "select a collection" hint
        if dpg.does_item_exist("select_collection_hint"):
            dpg.configure_item("select_collection_hint", show=False)

        # Create document viewer once, reuse for additional collections
        container = "document_viewer_container"
        if self.document_viewer is None:
            if dpg.does_item_exist(container):
                dpg.delete_item(container, children_only=True)
                dpg.configure_item(container, show=True)

            self.document_viewer = DocumentViewer(
                client=self._active_client,
                on_document_change=lambda: (
                    self.database_tree.refresh() if self.database_tree else None
                ),
            )
            self.document_viewer.create(parent=container)
        else:
            if dpg.does_item_exist(container):
                dpg.configure_item(container, show=True)

        # Open (or switch to) collection tab
        self.document_viewer.load_collection(database, collection)

        # Switch to Documents tab
        if dpg.does_item_exist("content_tabs") and dpg.does_item_exist("documents_tab"):
            dpg.set_value("content_tabs", dpg.get_alias_id("documents_tab"))

        # Sync query console context
        if self.query_console:
            self.query_console.set_context(database, collection)

    def _on_database_selected(self, database: str):
        if self.status_bar:
            self.status_bar.set_database(database)

    # ================================================================
    #  VIEWPORT / PREFERENCES
    # ================================================================

    def _on_viewport_resize(self, sender, app_data):
        w, h = dpg.get_viewport_width(), dpg.get_viewport_height()
        if self.status_bar:
            self.status_bar.update_position(w, h)

    def _load_preferences(self):
        prefs = self.config_store.get_all_preferences()
        theme = prefs.get("theme", "dark")
        if theme == "light":
            self.theme_manager.apply_light_theme()
        else:
            self.theme_manager.apply_dark_theme()

    # ================================================================
    #  MENU / KEYBOARD HANDLERS
    # ================================================================

    def on_new_connection(self):
        self.show_new_connection_dialog()

    def on_disconnect(self):
        self._disconnect()

    def on_refresh(self):
        if self.database_tree:
            self.database_tree.refresh()
        if self.document_viewer:
            self.document_viewer.refresh()

    def on_toggle_theme(self):
        if self.theme_manager:
            cur = self.config_store.get_preference("theme", "dark")
            if cur == "dark":
                self.theme_manager.apply_light_theme()
                self.config_store.set_preference("theme", "light")
            else:
                self.theme_manager.apply_dark_theme()
                self.config_store.set_preference("theme", "dark")

    def on_show_server_stats(self):
        if self.server_stats:
            self.server_stats.show()
        else:
            toast_warning("Connect to a server first")

    def on_show_shortcuts(self):
        if self.keyboard_handler:
            self.keyboard_handler.show_shortcuts_dialog()

    def on_new_query_tab(self):
        if dpg.does_item_exist("content_tabs") and dpg.does_item_exist("query_tab"):
            dpg.set_value("content_tabs", dpg.get_alias_id("query_tab"))

    def on_execute_query(self):
        if self.query_console:
            self.query_console.execute_current()

    def on_toggle_fullscreen(self):
        pass

    def on_export(self):
        if self.import_export and self.document_viewer:
            db, coll = self.document_viewer.get_current_context()
            if db and coll:
                self.import_export.show_export_dialog(db, coll)
            else:
                toast_warning("Select a collection first")
        else:
            toast_warning("Connect to a server and select a collection first")

    def on_import(self):
        if self.import_export and self.document_viewer:
            db, coll = self.document_viewer.get_current_context()
            if db and coll:
                self.import_export.show_import_dialog(db, coll)
            else:
                toast_warning("Select a collection first")
        else:
            toast_warning("Connect to a server and select a collection first")

    def on_manage_indexes(self):
        if self.index_manager and self.document_viewer:
            db, coll = self.document_viewer.get_current_context()
            if db and coll:
                self.index_manager.show(db, coll)
            else:
                toast_warning("Select a collection first")
        else:
            toast_warning("Connect to a server and select a collection first")

    def on_analyze_schema(self):
        if self.schema_analyzer and self.document_viewer:
            db, coll = self.document_viewer.get_current_context()
            if db and coll:
                self.schema_analyzer.show(db, coll)
            else:
                toast_warning("Select a collection first")
        else:
            toast_warning("Connect to a server and select a collection first")


def main():
    app = MongoExplorer()
    app.run()


if __name__ == "__main__":
    main()
