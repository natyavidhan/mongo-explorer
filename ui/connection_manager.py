"""Connection Manager UI for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional, Callable
from models.connection import Connection, SSHConfig, TLSConfig
from db.config_store import get_config_store
from db.mongo_client import MongoClientWrapper
from ui.theme import get_theme_manager, MONGODB_GREEN
from ui.toast import toast_success, toast_error, toast_info
from utils.threading_utils import get_task_executor


class ConnectionDialog:
    """Dialog for creating/editing MongoDB connections."""
    
    def __init__(
        self,
        on_save: Optional[Callable[[Connection], None]] = None,
        on_connect: Optional[Callable[[Connection], None]] = None,
        connection: Optional[Connection] = None
    ):
        """
        Initialize connection dialog.
        
        Args:
            on_save: Callback when connection is saved
            on_connect: Callback when user connects successfully
            connection: Existing connection to edit
        """
        self.on_save = on_save
        self.on_connect = on_connect
        self._connection: Optional[Connection] = connection
        self._editing = connection is not None
        self._testing = False
    
    def show(self, connection: Optional[Connection] = None):
        """
        Show the connection dialog.
        
        Args:
            connection: Existing connection to edit, or None for new (can override __init__ param)
        """
        if connection is not None:
            self._connection = connection
            self._editing = True
        
        if dpg.does_item_exist("connection_dialog"):
            dpg.delete_item("connection_dialog")
        
        title = "Edit Connection" if self._editing else "New Connection"
        
        with dpg.window(
            label=title,
            tag="connection_dialog",
            modal=True,
            width=550,
            height=520,
            pos=[
                (dpg.get_viewport_width() - 550) // 2,
                (dpg.get_viewport_height() - 520) // 2
            ],
            no_resize=True,
            on_close=self._on_close
        ):
            # Connection Name
            dpg.add_text("Connection Name")
            dpg.add_input_text(
                tag="conn_name",
                default_value=connection.name if connection else "New Connection",
                width=-1,
                hint="My MongoDB Server"
            )
            
            dpg.add_spacer(height=10)
            
            # Connection URI
            dpg.add_text("Connection String (URI)")
            dpg.add_input_text(
                tag="conn_uri",
                default_value=connection.uri if connection else "mongodb://localhost:27017",
                width=-1,
                hint="mongodb://username:password@host:port/database",
                multiline=False,
                password=False
            )
            dpg.add_text(
                "Format: mongodb://[user:pass@]host[:port][/db][?options]",
                color=(128, 128, 135, 255)
            )
            
            dpg.add_spacer(height=10)
            
            # Color picker
            with dpg.group(horizontal=True):
                dpg.add_text("Connection Color")
                dpg.add_spacer(width=10)
                default_color = list(connection.color) if connection else list(MONGODB_GREEN)
                default_color = [c / 255.0 for c in default_color] + [1.0]
                dpg.add_color_edit(
                    tag="conn_color",
                    default_value=default_color,
                    no_alpha=True,
                    no_inputs=True,
                    width=100
                )
            
            dpg.add_spacer(height=10)
            
            # Advanced options in collapsible headers
            with dpg.collapsing_header(label="SSH Tunnel", default_open=False):
                ssh_enabled = connection.ssh_config.enabled if connection else False
                dpg.add_checkbox(
                    label="Enable SSH Tunnel",
                    tag="ssh_enabled",
                    default_value=ssh_enabled,
                    callback=self._toggle_ssh_fields
                )
                
                with dpg.group(tag="ssh_fields", show=ssh_enabled):
                    dpg.add_spacer(height=5)
                    
                    with dpg.group(horizontal=True):
                        with dpg.group():
                            dpg.add_text("SSH Host")
                            dpg.add_input_text(
                                tag="ssh_host",
                                default_value=connection.ssh_config.host if connection else "",
                                width=250,
                                hint="ssh.example.com"
                            )
                        dpg.add_spacer(width=10)
                        with dpg.group():
                            dpg.add_text("Port")
                            dpg.add_input_int(
                                tag="ssh_port",
                                default_value=connection.ssh_config.port if connection else 22,
                                width=80,
                                min_value=1,
                                max_value=65535
                            )
                    
                    dpg.add_text("Username")
                    dpg.add_input_text(
                        tag="ssh_username",
                        default_value=connection.ssh_config.username if connection else "",
                        width=-1
                    )
                    
                    dpg.add_text("Private Key Path (optional)")
                    with dpg.group(horizontal=True):
                        dpg.add_input_text(
                            tag="ssh_key_path",
                            default_value=connection.ssh_config.private_key_path if connection else "",
                            width=-50
                        )
                        dpg.add_button(label="...", width=40, callback=self._browse_ssh_key)
            
            with dpg.collapsing_header(label="TLS/SSL", default_open=False):
                tls_enabled = connection.tls_config.enabled if connection else False
                dpg.add_checkbox(
                    label="Enable TLS/SSL",
                    tag="tls_enabled",
                    default_value=tls_enabled,
                    callback=self._toggle_tls_fields
                )
                
                with dpg.group(tag="tls_fields", show=tls_enabled):
                    dpg.add_spacer(height=5)
                    
                    dpg.add_text("CA Certificate File (optional)")
                    with dpg.group(horizontal=True):
                        dpg.add_input_text(
                            tag="tls_ca_file",
                            default_value=connection.tls_config.ca_file if connection else "",
                            width=-50
                        )
                        dpg.add_button(label="...", width=40, callback=lambda: self._browse_file("tls_ca_file"))
                    
                    dpg.add_text("Client Certificate File (optional)")
                    with dpg.group(horizontal=True):
                        dpg.add_input_text(
                            tag="tls_cert_file",
                            default_value=connection.tls_config.cert_file if connection else "",
                            width=-50
                        )
                        dpg.add_button(label="...", width=40, callback=lambda: self._browse_file("tls_cert_file"))
                    
                    dpg.add_spacer(height=5)
                    dpg.add_checkbox(
                        label="Allow invalid certificates",
                        tag="tls_allow_invalid_certs",
                        default_value=connection.tls_config.allow_invalid_certificates if connection else False
                    )
                    dpg.add_checkbox(
                        label="Allow invalid hostnames",
                        tag="tls_allow_invalid_hosts",
                        default_value=connection.tls_config.allow_invalid_hostnames if connection else False
                    )
            
            dpg.add_spacer(height=10)
            
            # Favorite checkbox
            dpg.add_checkbox(
                label="Add to favorites",
                tag="conn_favorite",
                default_value=connection.is_favorite if connection else False
            )
            
            dpg.add_spacer(height=15)
            
            # Test connection status
            dpg.add_text("", tag="conn_test_status", color=(128, 128, 135, 255))
            
            dpg.add_spacer(height=10)
            
            # Buttons
            with dpg.group(horizontal=True):
                dpg.add_button(
                    label="Test Connection",
                    tag="conn_test_btn",
                    callback=self._test_connection,
                    width=130
                )
                
                dpg.add_spacer(width=-1)
                
                dpg.add_button(
                    label="Cancel",
                    callback=self._on_close,
                    width=100
                )
                dpg.add_spacer(width=10)
                
                save_btn = dpg.add_button(
                    label="Save & Connect" if not self._editing else "Save",
                    callback=self._save_and_connect if not self._editing else self._save,
                    width=120
                )
                dpg.bind_item_theme(save_btn, get_theme_manager().get_button_theme("primary"))
    
    def _toggle_ssh_fields(self, sender, app_data):
        """Toggle SSH fields visibility."""
        dpg.configure_item("ssh_fields", show=app_data)
    
    def _toggle_tls_fields(self, sender, app_data):
        """Toggle TLS fields visibility."""
        dpg.configure_item("tls_fields", show=app_data)
    
    def _browse_ssh_key(self):
        """Open file dialog for SSH key."""
        dpg.add_file_dialog(
            label="Select SSH Private Key",
            callback=lambda s, a: self._on_file_selected("ssh_key_path", a),
            cancel_callback=lambda: None,
            width=600,
            height=400,
            modal=True
        )
    
    def _browse_file(self, target_field: str):
        """Open file dialog for certificate files."""
        dpg.add_file_dialog(
            label="Select File",
            callback=lambda s, a: self._on_file_selected(target_field, a),
            cancel_callback=lambda: None,
            width=600,
            height=400,
            modal=True
        )
    
    def _on_file_selected(self, target_field: str, app_data: dict):
        """Handle file selection."""
        if app_data and "file_path_name" in app_data:
            dpg.set_value(target_field, app_data["file_path_name"])
    
    def _get_connection_from_form(self) -> Connection:
        """Build Connection object from form data."""
        # Get color and convert from 0-1 to 0-255
        color_float = dpg.get_value("conn_color")
        color = tuple(int(c * 255) for c in color_float[:3])
        
        ssh_config = SSHConfig(
            enabled=dpg.get_value("ssh_enabled"),
            host=dpg.get_value("ssh_host"),
            port=dpg.get_value("ssh_port"),
            username=dpg.get_value("ssh_username"),
            private_key_path=dpg.get_value("ssh_key_path"),
        )
        
        tls_config = TLSConfig(
            enabled=dpg.get_value("tls_enabled"),
            ca_file=dpg.get_value("tls_ca_file"),
            cert_file=dpg.get_value("tls_cert_file"),
            allow_invalid_certificates=dpg.get_value("tls_allow_invalid_certs"),
            allow_invalid_hostnames=dpg.get_value("tls_allow_invalid_hosts"),
        )
        
        return Connection(
            id=self._connection.id if self._connection else None,
            name=dpg.get_value("conn_name"),
            uri=dpg.get_value("conn_uri"),
            color=color,
            ssh_config=ssh_config,
            tls_config=tls_config,
            is_favorite=dpg.get_value("conn_favorite"),
        )
    
    def _test_connection(self):
        """Test the connection."""
        if self._testing:
            return
        
        self._testing = True
        dpg.set_value("conn_test_status", "Testing connection...")
        dpg.configure_item("conn_test_status", color=(230, 180, 30, 255))
        dpg.configure_item("conn_test_btn", enabled=False)
        
        connection = self._get_connection_from_form()
        wrapper = MongoClientWrapper(connection)
        
        def do_test():
            return wrapper.test_connection(timeout_ms=5000)
        
        def on_success(result):
            success, message = result
            if success:
                dpg.set_value("conn_test_status", f"✓ {message}")
                dpg.configure_item("conn_test_status", color=(0, 237, 100, 255))
            else:
                dpg.set_value("conn_test_status", f"✕ {message}")
                dpg.configure_item("conn_test_status", color=(220, 60, 60, 255))
        
        def on_error(error):
            dpg.set_value("conn_test_status", f"✕ Error: {str(error)}")
            dpg.configure_item("conn_test_status", color=(220, 60, 60, 255))
        
        def on_complete():
            self._testing = False
            dpg.configure_item("conn_test_btn", enabled=True)
        
        get_task_executor().submit(
            do_test,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _save(self):
        """Save the connection without connecting."""
        connection = self._get_connection_from_form()
        
        # Validate
        if not connection.name.strip():
            toast_error("Connection name is required")
            return
        if not connection.uri.strip():
            toast_error("Connection URI is required")
            return
        
        # Save to database
        store = get_config_store()
        connection.id = store.save_connection(connection)
        
        toast_success(f"Connection '{connection.name}' saved")
        self._on_close()
        
        # Trigger save callback
        if self.on_save:
            self.on_save(connection)
    
    def _save_and_connect(self):
        """Save the connection and connect."""
        connection = self._get_connection_from_form()
        
        # Validate
        if not connection.name.strip():
            toast_error("Connection name is required")
            return
        if not connection.uri.strip():
            toast_error("Connection URI is required")
            return
        
        # Save to database
        store = get_config_store()
        connection.id = store.save_connection(connection)
        
        toast_info(f"Connecting to '{connection.name}'...")
        self._on_close()
        
        # Trigger save callback
        if self.on_save:
            self.on_save(connection)
        
        # Trigger connection
        if self.on_connect:
            self.on_connect(connection)
    
    def _on_close(self):
        """Close the dialog."""
        if dpg.does_item_exist("connection_dialog"):
            dpg.delete_item("connection_dialog")


class ConnectionsPanel:
    """Left panel showing saved connections."""
    
    def __init__(self, on_connect: Callable[[Connection], None], on_edit: Callable[[Connection], None]):
        """
        Initialize connections panel.
        
        Args:
            on_connect: Callback when user wants to connect
            on_edit: Callback when user wants to edit a connection
        """
        self.on_connect = on_connect
        self.on_edit = on_edit
        self._window_id: Optional[int] = None
        self._connections: list[Connection] = []
    
    def create(self, parent: Optional[int] = None) -> int:
        """Create the connections panel."""
        with dpg.child_window(
            label="Connections",
            parent=parent,
            width=280,
            border=True,
            tag="connections_panel"
        ) as self._window_id:
            # Header with add button
            with dpg.group(horizontal=True):
                dpg.add_text("Connections", color=(200, 200, 200, 255))
                dpg.add_spacer(width=-1)
                add_btn = dpg.add_button(label="+", width=25, callback=self._on_add_click)
                with dpg.tooltip(add_btn):
                    dpg.add_text("New Connection (Ctrl+N)")
            
            dpg.add_separator()
            
            # Search filter
            dpg.add_input_text(
                tag="connections_filter",
                hint="Filter connections...",
                width=-1,
                callback=self._on_filter_change
            )
            
            dpg.add_spacer(height=5)
            
            # Connections list
            with dpg.child_window(
                tag="connections_list_container",
                autosize_x=True,
                autosize_y=True,
                border=False
            ):
                dpg.add_text("No saved connections", tag="no_connections_text", color=(128, 128, 135, 255))
        
        # Load connections
        self.refresh()
        
        return self._window_id
    
    def refresh(self):
        """Refresh the connections list from database."""
        store = get_config_store()
        self._connections = store.get_all_connections()
        self._render_connections()
    
    def _render_connections(self, filter_text: str = ""):
        """Render the connections list."""
        container = "connections_list_container"
        
        # Clear existing items
        dpg.delete_item(container, children_only=True)
        
        # Filter connections
        filtered = self._connections
        if filter_text:
            filter_lower = filter_text.lower()
            filtered = [c for c in self._connections if filter_lower in c.name.lower()]
        
        if not filtered:
            if filter_text:
                dpg.add_text("No matching connections", parent=container, color=(128, 128, 135, 255))
            else:
                dpg.add_text("No saved connections", parent=container, color=(128, 128, 135, 255))
                dpg.add_spacer(parent=container, height=5)
                dpg.add_text("Click + to add a connection", parent=container, color=(128, 128, 135, 255))
            return
        
        # Favorites first
        favorites = [c for c in filtered if c.is_favorite]
        regular = [c for c in filtered if not c.is_favorite]
        
        if favorites:
            dpg.add_text("★ Favorites", parent=container, color=(230, 180, 30, 255))
            for conn in favorites:
                self._render_connection_item(conn, container)
            dpg.add_spacer(parent=container, height=10)
        
        if regular:
            if favorites:
                dpg.add_text("All Connections", parent=container, color=(128, 128, 135, 255))
            for conn in regular:
                self._render_connection_item(conn, container)
    
    def _render_connection_item(self, connection: Connection, parent: int):
        """Render a single connection item."""
        tag = f"conn_item_{connection.id}"
        
        with dpg.group(horizontal=True, parent=parent, tag=tag):
            # Color indicator
            dpg.add_text("●", color=(*connection.color, 255))
            dpg.add_spacer(width=5)
            
            # Connection name (clickable)
            name_btn = dpg.add_selectable(
                label=connection.name,
                width=-60,
                callback=lambda s, a, u: self.on_connect(u),
                user_data=connection
            )
            
            # Double-click to connect
            with dpg.item_handler_registry() as handler:
                dpg.add_item_double_clicked_handler(callback=lambda s, a, u: self.on_connect(u), user_data=connection)
            dpg.bind_item_handler_registry(name_btn, handler)
            
            # Action buttons
            edit_btn = dpg.add_button(
                label="✎",
                width=25,
                callback=lambda s, a, u: self.on_edit(u),
                user_data=connection
            )
            with dpg.tooltip(edit_btn):
                dpg.add_text("Edit connection")
            
            del_btn = dpg.add_button(
                label="×",
                width=25,
                callback=lambda s, a, u: self._confirm_delete(u),
                user_data=connection
            )
            with dpg.tooltip(del_btn):
                dpg.add_text("Delete connection")
        
        # Context menu
        with dpg.popup(tag, mousebutton=dpg.mvMouseButton_Right):
            dpg.add_menu_item(label="Connect", callback=lambda: self.on_connect(connection))
            dpg.add_menu_item(label="Edit", callback=lambda: self.on_edit(connection))
            dpg.add_separator()
            dpg.add_menu_item(
                label="Remove from favorites" if connection.is_favorite else "Add to favorites",
                callback=lambda: self._toggle_favorite(connection)
            )
            dpg.add_separator()
            dpg.add_menu_item(label="Duplicate", callback=lambda: self._duplicate_connection(connection))
            dpg.add_menu_item(label="Delete", callback=lambda: self._confirm_delete(connection))
    
    def _on_add_click(self):
        """Handle add button click."""
        from ui.connection_manager import ConnectionDialog
        dialog = ConnectionDialog(on_connect=self.on_connect)
        dialog.show()
    
    def _on_filter_change(self, sender, app_data):
        """Handle filter text change."""
        self._render_connections(app_data)
    
    def _toggle_favorite(self, connection: Connection):
        """Toggle favorite status."""
        connection.is_favorite = not connection.is_favorite
        store = get_config_store()
        store.save_connection(connection)
        self.refresh()
    
    def _duplicate_connection(self, connection: Connection):
        """Duplicate a connection."""
        new_conn = Connection(
            name=f"{connection.name} (copy)",
            uri=connection.uri,
            color=connection.color,
            ssh_config=SSHConfig.from_dict(connection.ssh_config.to_dict()),
            tls_config=TLSConfig.from_dict(connection.tls_config.to_dict()),
        )
        store = get_config_store()
        store.save_connection(new_conn)
        toast_success(f"Connection duplicated")
        self.refresh()
    
    def _confirm_delete(self, connection: Connection):
        """Show delete confirmation dialog."""
        if dpg.does_item_exist("delete_confirm_dialog"):
            dpg.delete_item("delete_confirm_dialog")
        
        with dpg.window(
            label="Confirm Delete",
            tag="delete_confirm_dialog",
            modal=True,
            width=350,
            height=120,
            pos=[
                (dpg.get_viewport_width() - 350) // 2,
                (dpg.get_viewport_height() - 120) // 2
            ],
            no_resize=True
        ):
            dpg.add_text(f"Delete connection '{connection.name}'?")
            dpg.add_text("This action cannot be undone.", color=(128, 128, 135, 255))
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("delete_confirm_dialog")
                )
                dpg.add_spacer(width=10)
                del_btn = dpg.add_button(
                    label="Delete",
                    width=80,
                    callback=lambda: self._delete_connection(connection)
                )
                dpg.bind_item_theme(del_btn, get_theme_manager().get_button_theme("danger"))
    
    def _delete_connection(self, connection: Connection):
        """Delete a connection."""
        store = get_config_store()
        store.delete_connection(connection.id)
        toast_success(f"Connection '{connection.name}' deleted")
        dpg.delete_item("delete_confirm_dialog")
        self.refresh()
