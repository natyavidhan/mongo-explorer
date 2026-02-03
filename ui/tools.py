"""Index Manager for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional, Dict, List, Any
from datetime import datetime

from db.mongo_client import MongoClientWrapper
from ui.theme import get_theme_manager
from ui.toast import toast_success, toast_error, toast_warning, toast_info
from utils.threading_utils import get_task_executor
from utils.json_helpers import doc_to_json, json_to_doc


class IndexManager:
    """Index manager for viewing, creating, and dropping indexes."""
    
    def __init__(self, client: MongoClientWrapper):
        """
        Initialize index manager.
        
        Args:
            client: MongoDB client wrapper
        """
        self.client = client
        self._window_tag: Optional[str] = None
        self._current_database: Optional[str] = None
        self._current_collection: Optional[str] = None
        self._indexes: List[Dict[str, Any]] = []
    
    def show(self, database: str, collection: str):
        """Show the index manager for a collection."""
        self._current_database = database
        self._current_collection = collection
        
        tag = f"index_manager_{database}_{collection}"
        self._window_tag = tag
        
        # Close existing window if any
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        
        # Create window
        with dpg.window(
            label=f"Index Manager - {database}.{collection}",
            tag=tag,
            width=700,
            height=500,
            pos=[
                (dpg.get_viewport_width() - 700) // 2,
                (dpg.get_viewport_height() - 500) // 2
            ],
            on_close=lambda: dpg.delete_item(tag)
        ):
            # Toolbar
            with dpg.group(horizontal=True):
                create_btn = dpg.add_button(
                    label="+ Create Index",
                    callback=self._show_create_index_dialog
                )
                dpg.bind_item_theme(create_btn, get_theme_manager().get_button_theme("primary"))
                
                dpg.add_spacer(width=10)
                
                dpg.add_button(
                    label="Refresh",
                    callback=self._refresh_indexes
                )
                
                dpg.add_spacer(width=-1)
                
                dpg.add_loading_indicator(tag=f"{tag}_loading", style=0, radius=3, show=False)
            
            dpg.add_separator()
            
            # Index list
            with dpg.child_window(
                tag=f"{tag}_index_list",
                autosize_x=True,
                autosize_y=True,
                border=True
            ):
                dpg.add_text("Loading indexes...", color=(128, 128, 135, 255))
        
        # Load indexes
        self._refresh_indexes()
    
    def _refresh_indexes(self):
        """Refresh the index list."""
        if not self._current_database or not self._current_collection:
            return
        
        tag = self._window_tag
        
        # Show loading
        if dpg.does_item_exist(f"{tag}_loading"):
            dpg.configure_item(f"{tag}_loading", show=True)
        
        def do_load():
            return self.client.list_indexes(self._current_database, self._current_collection)
        
        def on_success(indexes):
            self._indexes = indexes
            self._render_indexes()
        
        def on_error(error):
            toast_error(f"Failed to load indexes: {str(error)}")
        
        def on_complete():
            if dpg.does_item_exist(f"{tag}_loading"):
                dpg.configure_item(f"{tag}_loading", show=False)
        
        get_task_executor().submit(
            do_load,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _render_indexes(self):
        """Render the index list."""
        tag = self._window_tag
        container = f"{tag}_index_list"
        
        if not dpg.does_item_exist(container):
            return
        
        dpg.delete_item(container, children_only=True)
        
        if not self._indexes:
            dpg.add_text("No indexes found", parent=container, color=(128, 128, 135, 255))
            return
        
        for idx in self._indexes:
            idx_name = idx.get("name", "unknown")
            is_id = idx_name == "_id_"
            
            with dpg.group(parent=container):
                with dpg.group(horizontal=True):
                    # Index name
                    dpg.add_text(idx_name, color=(0, 237, 100, 255) if not is_id else (200, 200, 200, 255))
                    
                    dpg.add_spacer(width=-1)
                    
                    # Index properties badges
                    if idx.get("unique"):
                        dpg.add_text("[UNIQUE]", color=(60, 145, 230, 255))
                    
                    if idx.get("sparse"):
                        dpg.add_text("[SPARSE]", color=(156, 120, 200, 255))
                    
                    if idx.get("ttl"):
                        dpg.add_text("[TTL]", color=(230, 180, 30, 255))
                    
                    if idx.get("text"):
                        dpg.add_text("[TEXT]", color=(0, 200, 200, 255))
                    
                    dpg.add_spacer(width=10)
                    
                    # Drop button (not for _id_)
                    if not is_id:
                        drop_btn = dpg.add_button(
                            label="Drop",
                            callback=lambda s, a, n=idx_name: self._confirm_drop_index(n),
                            small=True
                        )
                        dpg.bind_item_theme(drop_btn, get_theme_manager().get_button_theme("ghost"))
                
                # Key pattern
                key = idx.get("key", {})
                key_str = ", ".join([f"{k}: {v}" for k, v in key.items()])
                dpg.add_text(f"  Keys: {key_str}", color=(128, 128, 135, 255))
                
                # Additional info
                info_parts = []
                if "background" in idx:
                    info_parts.append("background" if idx["background"] else "foreground")
                if "expireAfterSeconds" in idx:
                    info_parts.append(f"TTL: {idx['expireAfterSeconds']}s")
                if "partialFilterExpression" in idx:
                    info_parts.append("partial")
                
                if info_parts:
                    dpg.add_text(f"  Options: {', '.join(info_parts)}", color=(100, 100, 110, 255))
                
                dpg.add_separator()
    
    def _show_create_index_dialog(self):
        """Show dialog to create a new index."""
        tag = "create_index_dialog"
        
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        
        with dpg.window(
            label="Create Index",
            tag=tag,
            modal=True,
            width=500,
            height=400,
            pos=[
                (dpg.get_viewport_width() - 500) // 2,
                (dpg.get_viewport_height() - 400) // 2
            ],
            no_resize=True,
            on_close=lambda: dpg.delete_item(tag)
        ):
            dpg.add_text("Create a new index")
            dpg.add_separator()
            dpg.add_spacer(height=10)
            
            # Index name (optional)
            dpg.add_text("Index Name (optional):")
            dpg.add_input_text(
                tag="new_index_name",
                hint="my_index_1 (auto-generated if empty)",
                width=-1
            )
            
            dpg.add_spacer(height=10)
            
            # Keys
            dpg.add_text("Keys (JSON):")
            dpg.add_input_text(
                tag="new_index_keys",
                hint='{ "field": 1 }  or  { "field": -1 }  or  { "field": "text" }',
                width=-1,
                multiline=True,
                height=60
            )
            dpg.add_text('Use 1 for ascending, -1 for descending, "text" for text index', color=(128, 128, 135, 255))
            
            dpg.add_spacer(height=10)
            
            # Options
            dpg.add_text("Options:")
            
            with dpg.group(horizontal=True):
                dpg.add_checkbox(label="Unique", tag="new_index_unique")
                dpg.add_spacer(width=20)
                dpg.add_checkbox(label="Sparse", tag="new_index_sparse")
                dpg.add_spacer(width=20)
                dpg.add_checkbox(label="Background", tag="new_index_background", default_value=True)
            
            dpg.add_spacer(height=10)
            
            # TTL
            with dpg.group(horizontal=True):
                dpg.add_checkbox(label="TTL Index", tag="new_index_ttl")
                dpg.add_spacer(width=10)
                dpg.add_text("Expire After Seconds:")
                dpg.add_input_int(
                    tag="new_index_expire",
                    default_value=3600,
                    width=100,
                    min_value=0
                )
            
            dpg.add_spacer(height=10)
            
            # Partial filter
            dpg.add_text("Partial Filter Expression (optional):")
            dpg.add_input_text(
                tag="new_index_partial",
                hint='{ "field": { "$gt": 0 } }',
                width=-1
            )
            
            dpg.add_spacer(height=20)
            
            # Buttons
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item(tag)
                )
                dpg.add_spacer(width=10)
                create_btn = dpg.add_button(
                    label="Create",
                    width=80,
                    callback=self._do_create_index
                )
                dpg.bind_item_theme(create_btn, get_theme_manager().get_button_theme("primary"))
    
    def _do_create_index(self):
        """Create the index."""
        # Get values
        name = dpg.get_value("new_index_name").strip() or None
        keys_text = dpg.get_value("new_index_keys").strip()
        unique = dpg.get_value("new_index_unique")
        sparse = dpg.get_value("new_index_sparse")
        background = dpg.get_value("new_index_background")
        is_ttl = dpg.get_value("new_index_ttl")
        expire_seconds = dpg.get_value("new_index_expire")
        partial_text = dpg.get_value("new_index_partial").strip()
        
        if not keys_text:
            toast_error("Index keys are required")
            return
        
        try:
            keys = json_to_doc(keys_text)
        except Exception as e:
            toast_error(f"Invalid keys JSON: {str(e)}")
            return
        
        # Build options
        options = {
            "unique": unique,
            "sparse": sparse,
            "background": background
        }
        
        if name:
            options["name"] = name
        
        if is_ttl:
            options["expireAfterSeconds"] = expire_seconds
        
        if partial_text:
            try:
                options["partialFilterExpression"] = json_to_doc(partial_text)
            except Exception as e:
                toast_error(f"Invalid partial filter JSON: {str(e)}")
                return
        
        # Create index
        def do_create():
            return self.client.create_index(
                self._current_database,
                self._current_collection,
                list(keys.items()),
                **options
            )
        
        def on_success(index_name):
            toast_success(f"Index '{index_name}' created")
            dpg.delete_item("create_index_dialog")
            self._refresh_indexes()
        
        def on_error(error):
            toast_error(f"Failed to create index: {str(error)}")
        
        get_task_executor().submit(do_create, on_success=on_success, on_error=on_error)
    
    def _confirm_drop_index(self, index_name: str):
        """Confirm dropping an index."""
        tag = "drop_index_confirm"
        
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        
        with dpg.window(
            label="Confirm Drop Index",
            tag=tag,
            modal=True,
            width=400,
            height=130,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 130) // 2
            ],
            no_resize=True
        ):
            dpg.add_text(f"Drop index '{index_name}'?")
            dpg.add_text("This action cannot be undone!", color=(220, 60, 60, 255))
            
            dpg.add_spacer(height=20)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item(tag)
                )
                dpg.add_spacer(width=10)
                drop_btn = dpg.add_button(
                    label="Drop",
                    width=80,
                    callback=lambda: self._do_drop_index(index_name)
                )
                dpg.bind_item_theme(drop_btn, get_theme_manager().get_button_theme("danger"))
    
    def _do_drop_index(self, index_name: str):
        """Drop an index."""
        dpg.delete_item("drop_index_confirm")
        
        def do_drop():
            return self.client.drop_index(
                self._current_database,
                self._current_collection,
                index_name
            )
        
        def on_success(result):
            toast_success(f"Index '{index_name}' dropped")
            self._refresh_indexes()
        
        def on_error(error):
            toast_error(f"Failed to drop index: {str(error)}")
        
        get_task_executor().submit(do_drop, on_success=on_success, on_error=on_error)


class SchemaAnalyzer:
    """Schema analyzer for examining collection schemas."""
    
    def __init__(self, client: MongoClientWrapper):
        """
        Initialize schema analyzer.
        
        Args:
            client: MongoDB client wrapper
        """
        self.client = client
    
    def show(self, database: str, collection: str):
        """Show schema analysis for a collection."""
        tag = f"schema_{database}_{collection}"
        
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        
        with dpg.window(
            label=f"Schema Analysis - {database}.{collection}",
            tag=tag,
            width=600,
            height=500,
            pos=[
                (dpg.get_viewport_width() - 600) // 2,
                (dpg.get_viewport_height() - 500) // 2
            ],
            on_close=lambda: dpg.delete_item(tag)
        ):
            with dpg.group(horizontal=True):
                dpg.add_text("Sample Size:")
                dpg.add_input_int(
                    tag=f"{tag}_sample_size",
                    default_value=1000,
                    width=100,
                    min_value=10,
                    max_value=10000
                )
                
                dpg.add_spacer(width=10)
                
                analyze_btn = dpg.add_button(
                    label="Analyze",
                    callback=lambda: self._run_analysis(database, collection, tag)
                )
                dpg.bind_item_theme(analyze_btn, get_theme_manager().get_button_theme("primary"))
                
                dpg.add_spacer(width=-1)
                dpg.add_loading_indicator(tag=f"{tag}_loading", style=0, radius=3, show=False)
            
            dpg.add_separator()
            
            with dpg.child_window(
                tag=f"{tag}_results",
                autosize_x=True,
                autosize_y=True,
                border=True
            ):
                dpg.add_text("Click 'Analyze' to start schema analysis", color=(128, 128, 135, 255))
        
        # Auto-run analysis
        self._run_analysis(database, collection, tag)
    
    def _run_analysis(self, database: str, collection: str, tag: str):
        """Run schema analysis."""
        sample_size = dpg.get_value(f"{tag}_sample_size") if dpg.does_item_exist(f"{tag}_sample_size") else 1000
        
        if dpg.does_item_exist(f"{tag}_loading"):
            dpg.configure_item(f"{tag}_loading", show=True)
        
        def do_analyze():
            return self.client.analyze_schema(database, collection, sample_size)
        
        def on_success(schema):
            self._display_schema(schema, tag)
        
        def on_error(error):
            toast_error(f"Schema analysis failed: {str(error)}")
            container = f"{tag}_results"
            if dpg.does_item_exist(container):
                dpg.delete_item(container, children_only=True)
                dpg.add_text(f"Error: {str(error)}", parent=container, color=(220, 60, 60, 255))
        
        def on_complete():
            if dpg.does_item_exist(f"{tag}_loading"):
                dpg.configure_item(f"{tag}_loading", show=False)
        
        get_task_executor().submit(
            do_analyze,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _display_schema(self, schema: Dict[str, Any], tag: str):
        """Display schema analysis results."""
        container = f"{tag}_results"
        
        if not dpg.does_item_exist(container):
            return
        
        dpg.delete_item(container, children_only=True)
        
        sample_count = schema.get("sample_count", 0)
        fields = schema.get("fields", {})
        
        dpg.add_text(f"Analyzed {sample_count} documents", parent=container, color=(128, 128, 135, 255))
        dpg.add_separator(parent=container)
        dpg.add_spacer(parent=container, height=10)
        
        # Field table
        with dpg.table(
            parent=container,
            header_row=True,
            resizable=True,
            borders_innerH=True,
            borders_innerV=True,
            borders_outerH=True,
            borders_outerV=True,
            row_background=True
        ):
            dpg.add_table_column(label="Field", width_fixed=True, init_width_or_weight=200)
            dpg.add_table_column(label="Types", width_fixed=True, init_width_or_weight=150)
            dpg.add_table_column(label="Occurrence", width_fixed=True, init_width_or_weight=80)
            dpg.add_table_column(label="Unique", width_fixed=True, init_width_or_weight=80)
            dpg.add_table_column(label="Sample Values")
            
            for field_name, field_info in sorted(fields.items()):
                with dpg.table_row():
                    # Field name
                    dpg.add_text(field_name)
                    
                    # Types
                    types = field_info.get("types", [])
                    types_str = ", ".join(types[:3])
                    if len(types) > 3:
                        types_str += f" (+{len(types) - 3})"
                    dpg.add_text(types_str)
                    
                    # Occurrence percentage
                    occurrence = field_info.get("occurrence", 0)
                    percentage = (occurrence / sample_count * 100) if sample_count > 0 else 0
                    dpg.add_text(f"{percentage:.1f}%")
                    
                    # Unique count
                    unique = field_info.get("unique_count", 0)
                    dpg.add_text(str(unique))
                    
                    # Sample values
                    samples = field_info.get("sample_values", [])
                    sample_str = ", ".join([str(s)[:20] for s in samples[:3]])
                    dpg.add_text(sample_str, color=(128, 128, 135, 255))


class ServerStats:
    """Server statistics dashboard."""
    
    def __init__(self, client: MongoClientWrapper):
        """
        Initialize server stats.
        
        Args:
            client: MongoDB client wrapper
        """
        self.client = client
        self._window_tag: Optional[str] = None
        self._auto_refresh = False
    
    def show(self):
        """Show server stats window."""
        tag = "server_stats_window"
        self._window_tag = tag
        
        if dpg.does_item_exist(tag):
            dpg.focus_item(tag)
            return
        
        with dpg.window(
            label="Server Statistics",
            tag=tag,
            width=700,
            height=500,
            pos=[
                (dpg.get_viewport_width() - 700) // 2,
                (dpg.get_viewport_height() - 500) // 2
            ],
            on_close=lambda: self._on_close()
        ):
            # Toolbar
            with dpg.group(horizontal=True):
                dpg.add_button(
                    label="Refresh",
                    callback=self._refresh_stats
                )
                
                dpg.add_spacer(width=10)
                
                dpg.add_checkbox(
                    label="Auto-refresh (5s)",
                    tag=f"{tag}_auto_refresh",
                    callback=self._toggle_auto_refresh
                )
                
                dpg.add_spacer(width=-1)
                dpg.add_loading_indicator(tag=f"{tag}_loading", style=0, radius=3, show=False)
            
            dpg.add_separator()
            
            # Stats content
            with dpg.child_window(
                tag=f"{tag}_content",
                autosize_x=True,
                autosize_y=True,
                border=False
            ):
                dpg.add_text("Loading...", color=(128, 128, 135, 255))
        
        self._refresh_stats()
    
    def _on_close(self):
        """Handle window close."""
        self._auto_refresh = False
        if dpg.does_item_exist(self._window_tag):
            dpg.delete_item(self._window_tag)
    
    def _toggle_auto_refresh(self, sender, value):
        """Toggle auto-refresh."""
        self._auto_refresh = value
        if value:
            self._auto_refresh_loop()
    
    def _auto_refresh_loop(self):
        """Auto-refresh loop."""
        if not self._auto_refresh or not dpg.does_item_exist(self._window_tag):
            return
        
        self._refresh_stats()
        
        # Schedule next refresh
        # Note: DearPyGui doesn't have a direct timer, so this would need
        # to be called from the main loop or use threading
    
    def _refresh_stats(self):
        """Refresh server statistics."""
        tag = self._window_tag
        
        if dpg.does_item_exist(f"{tag}_loading"):
            dpg.configure_item(f"{tag}_loading", show=True)
        
        def do_load():
            return self.client.get_server_status()
        
        def on_success(stats):
            self._display_stats(stats)
        
        def on_error(error):
            toast_error(f"Failed to load server stats: {str(error)}")
        
        def on_complete():
            if dpg.does_item_exist(f"{tag}_loading"):
                dpg.configure_item(f"{tag}_loading", show=False)
        
        get_task_executor().submit(
            do_load,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _display_stats(self, stats: Dict[str, Any]):
        """Display server statistics."""
        tag = self._window_tag
        container = f"{tag}_content"
        
        if not dpg.does_item_exist(container):
            return
        
        dpg.delete_item(container, children_only=True)
        
        # Server info
        dpg.add_text("Server Information", parent=container, color=(200, 200, 200, 255))
        dpg.add_separator(parent=container)
        
        with dpg.group(parent=container, horizontal=True):
            with dpg.group():
                dpg.add_text(f"Host: {stats.get('host', 'Unknown')}")
                dpg.add_text(f"Version: {stats.get('version', 'Unknown')}")
                dpg.add_text(f"Uptime: {self._format_uptime(stats.get('uptime', 0))}")
            
            dpg.add_spacer(width=50)
            
            with dpg.group():
                dpg.add_text(f"Process: {stats.get('process', 'Unknown')}")
                dpg.add_text(f"PID: {stats.get('pid', 'Unknown')}")
        
        dpg.add_spacer(parent=container, height=15)
        
        # Connection stats
        dpg.add_text("Connections", parent=container, color=(200, 200, 200, 255))
        dpg.add_separator(parent=container)
        
        connections = stats.get("connections", {})
        with dpg.group(parent=container, horizontal=True):
            dpg.add_text(f"Current: {connections.get('current', 0)}")
            dpg.add_spacer(width=30)
            dpg.add_text(f"Available: {connections.get('available', 0)}")
            dpg.add_spacer(width=30)
            dpg.add_text(f"Total Created: {connections.get('totalCreated', 0)}")
        
        dpg.add_spacer(parent=container, height=15)
        
        # Operations
        dpg.add_text("Operation Counters", parent=container, color=(200, 200, 200, 255))
        dpg.add_separator(parent=container)
        
        opcounters = stats.get("opcounters", {})
        with dpg.group(parent=container, horizontal=True):
            for op in ["insert", "query", "update", "delete", "getmore", "command"]:
                dpg.add_text(f"{op.title()}: {opcounters.get(op, 0):,}")
                dpg.add_spacer(width=20)
        
        dpg.add_spacer(parent=container, height=15)
        
        # Memory
        dpg.add_text("Memory (MB)", parent=container, color=(200, 200, 200, 255))
        dpg.add_separator(parent=container)
        
        mem = stats.get("mem", {})
        with dpg.group(parent=container, horizontal=True):
            dpg.add_text(f"Resident: {mem.get('resident', 0):,}")
            dpg.add_spacer(width=30)
            dpg.add_text(f"Virtual: {mem.get('virtual', 0):,}")
            dpg.add_spacer(width=30)
            dpg.add_text(f"Mapped: {mem.get('mapped', 0):,}")
        
        dpg.add_spacer(parent=container, height=15)
        
        # Network
        dpg.add_text("Network", parent=container, color=(200, 200, 200, 255))
        dpg.add_separator(parent=container)
        
        network = stats.get("network", {})
        with dpg.group(parent=container, horizontal=True):
            bytes_in = network.get("bytesIn", 0)
            bytes_out = network.get("bytesOut", 0)
            dpg.add_text(f"Bytes In: {self._format_bytes(bytes_in)}")
            dpg.add_spacer(width=30)
            dpg.add_text(f"Bytes Out: {self._format_bytes(bytes_out)}")
            dpg.add_spacer(width=30)
            dpg.add_text(f"Requests: {network.get('numRequests', 0):,}")
        
        dpg.add_spacer(parent=container, height=15)
        
        # Last updated
        dpg.add_text(
            f"Last updated: {datetime.now().strftime('%H:%M:%S')}",
            parent=container,
            color=(128, 128, 135, 255)
        )
    
    def _format_uptime(self, seconds: int) -> str:
        """Format uptime in human readable format."""
        days = seconds // 86400
        hours = (seconds % 86400) // 3600
        minutes = (seconds % 3600) // 60
        
        parts = []
        if days > 0:
            parts.append(f"{days}d")
        if hours > 0:
            parts.append(f"{hours}h")
        if minutes > 0 or not parts:
            parts.append(f"{minutes}m")
        
        return " ".join(parts)
    
    def _format_bytes(self, bytes_val: int) -> str:
        """Format bytes in human readable format."""
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if bytes_val < 1024:
                return f"{bytes_val:.1f} {unit}"
            bytes_val /= 1024
        return f"{bytes_val:.1f} PB"
