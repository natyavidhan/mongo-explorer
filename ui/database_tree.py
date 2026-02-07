"""Database Explorer Tree for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional, Callable, Any
from db.mongo_client import MongoClientWrapper
from ui.theme import get_theme_manager, MONGODB_GREEN
from ui.toast import toast_success, toast_error, toast_warning
from utils.threading_utils import get_task_executor


class DatabaseTree:
    """Tree view showing databases, collections, and indexes."""
    
    def __init__(
        self,
        client: MongoClientWrapper,
        on_collection_select: Callable[[str, str], None],
        on_database_select: Callable[[str], None]
    ):
        """
        Initialize database tree.
        
        Args:
            client: MongoDB client wrapper
            on_collection_select: Callback(database, collection) when collection selected
            on_database_select: Callback(database) when database selected
        """
        self.client = client
        self.on_collection_select = on_collection_select
        self.on_database_select = on_database_select
        self._window_id: Optional[int] = None
        self._tree_container_id: Optional[int] = None
        self._databases: list[dict] = []
        self._expanded_databases: set[str] = set()
        self._selected_database: Optional[str] = None
        self._selected_collection: Optional[str] = None
        self._loading = False
    
    def create(self, parent: Optional[int] = None) -> int:
        """Create the database tree panel."""
        with dpg.child_window(
            parent=parent,
            autosize_x=True,
            autosize_y=True,
            border=False,
            tag="database_tree_panel"
        ) as self._window_id:
            # Header
            with dpg.group(horizontal=True):
                dpg.add_text("Databases", color=(200, 200, 200, 255))
                dpg.add_spacer(width=-1)
                
                refresh_btn = dpg.add_button(
                    label="R",
                    width=25,
                    callback=self.refresh
                )
                with dpg.tooltip(refresh_btn):
                    dpg.add_text("Refresh (F5)")
                
                add_btn = dpg.add_button(
                    label="+",
                    width=25,
                    callback=self._show_create_database_dialog
                )
                with dpg.tooltip(add_btn):
                    dpg.add_text("Create Database")
            
            dpg.add_separator()
            
            # Search/filter
            dpg.add_input_text(
                tag="db_tree_filter",
                hint="Filter databases...",
                width=-1,
                callback=self._on_filter_change
            )
            
            dpg.add_spacer(height=5)
            
            # Tree container
            with dpg.child_window(
                tag="db_tree_container",
                autosize_x=True,
                autosize_y=True,
                border=False
            ) as self._tree_container_id:
                # Loading state
                dpg.add_loading_indicator(
                    tag="db_tree_loading",
                    style=0,
                    radius=3,
                    show=False
                )
                dpg.add_text("No databases", tag="db_tree_empty", color=(128, 128, 135, 255))
        
        return self._window_id
    
    def refresh(self):
        """Refresh the database list, including all collections."""
        if self._loading or not self.client.is_connected:
            return
        
        self._loading = True
        
        # Show loading state
        if dpg.does_item_exist("db_tree_loading"):
            dpg.configure_item("db_tree_loading", show=True)
        
        def do_refresh():
            """Fetch all databases and their collections in one go."""
            databases = self.client.list_databases()
            # Eagerly fetch collections for each database
            for db in databases:
                try:
                    db["_collections"] = self.client.list_collections(db["name"])
                except Exception:
                    db["_collections"] = []
            return databases
        
        def on_success(databases):
            self._databases = databases
            self._render_tree()
        
        def on_error(error):
            toast_error(f"Failed to load databases: {str(error)}")
        
        def on_complete():
            self._loading = False
            if dpg.does_item_exist("db_tree_loading"):
                dpg.configure_item("db_tree_loading", show=False)
        
        get_task_executor().submit(
            do_refresh,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _render_tree(self, filter_text: str = ""):
        """Render the complete database tree synchronously."""
        container = self._tree_container_id
        
        # Clear existing items except loading indicator and empty text
        for child in dpg.get_item_children(container, 1) or []:
            alias = dpg.get_item_alias(child) or ""
            if alias not in ("db_tree_loading", "db_tree_empty"):
                dpg.delete_item(child)
        
        # Filter databases
        filtered = self._databases
        if filter_text:
            fl = filter_text.lower()
            filtered = [db for db in self._databases if fl in db["name"].lower()]
        
        # Hide/show empty message
        if dpg.does_item_exist("db_tree_empty"):
            dpg.configure_item("db_tree_empty", show=not filtered)
        
        if not filtered:
            return
        
        # Render each database with its collections inline
        for db in filtered:
            self._render_database_node(db, container)
    
    def _render_database_node(self, db: dict, parent):
        """Render a database node with all collections already loaded."""
        db_name = db["name"]
        collections = db.get("_collections", [])
        is_expanded = db_name in self._expanded_databases
        
        with dpg.collapsing_header(
            label=f"  {db_name}  ({len(collections)})",
            parent=parent,
            default_open=is_expanded,
        ):
            if not collections:
                dpg.add_text(
                    "  No collections",
                    color=(128, 128, 135, 255),
                )
            else:
                for coll in collections:
                    coll_name = coll["name"]
                    is_sel = (
                        db_name == self._selected_database
                        and coll_name == self._selected_collection
                    )
                    dpg.add_selectable(
                        label=f"    {coll_name}",
                        default_value=is_sel,
                        user_data=(db_name, coll_name),
                        callback=lambda s, a, u: self._on_collection_click(u[0], u[1]),
                    )
    
    def _on_collection_click(self, db_name: str, coll_name: str):
        """Handle collection selection."""
        self._selected_database = db_name
        self._selected_collection = coll_name
        self.on_collection_select(db_name, coll_name)
    
    def _on_database_click(self, db_name: str):
        """Handle database selection."""
        self._selected_database = db_name
        self._selected_collection = None
        self.on_database_select(db_name)
    
    def _on_filter_change(self, sender, app_data):
        """Handle filter text change."""
        self._render_tree(app_data)
    
    def _refresh_database(self, db_name: str):
        """Refresh by re-fetching everything."""
        self.refresh()
    
    # ==================== Dialogs ====================
    
    def _show_create_database_dialog(self):
        """Show dialog to create a new database."""
        if dpg.does_item_exist("create_db_dialog"):
            dpg.delete_item("create_db_dialog")
        
        with dpg.window(
            label="Create Database",
            tag="create_db_dialog",
            modal=True,
            width=400,
            height=180,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 180) // 2
            ],
            no_resize=True
        ):
            dpg.add_text("Database Name")
            dpg.add_input_text(tag="new_db_name", width=-1, hint="my_database")
            
            dpg.add_spacer(height=5)
            dpg.add_text("Collection Name (required for initial collection)")
            dpg.add_input_text(tag="new_coll_name", width=-1, hint="my_collection")
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("create_db_dialog")
                )
                dpg.add_spacer(width=10)
                create_btn = dpg.add_button(
                    label="Create",
                    width=80,
                    callback=self._create_database
                )
                dpg.bind_item_theme(create_btn, get_theme_manager().get_button_theme("primary"))
    
    def _create_database(self):
        """Create a new database."""
        db_name = dpg.get_value("new_db_name").strip()
        coll_name = dpg.get_value("new_coll_name").strip()
        
        if not db_name:
            toast_error("Database name is required")
            return
        if not coll_name:
            toast_error("Initial collection name is required")
            return
        
        def do_create():
            return self.client.create_collection(db_name, coll_name)
        
        def on_success(result):
            if result:
                toast_success(f"Database '{db_name}' created")
                dpg.delete_item("create_db_dialog")
                self.refresh()
            else:
                toast_error(f"Failed to create database: {self.client.last_error}")
        
        def on_error(error):
            toast_error(f"Error: {str(error)}")
        
        get_task_executor().submit(do_create, on_success=on_success, on_error=on_error)
    
    def _show_create_collection_dialog(self, db_name: str):
        """Show dialog to create a new collection."""
        if dpg.does_item_exist("create_coll_dialog"):
            dpg.delete_item("create_coll_dialog")
        
        with dpg.window(
            label=f"Create Collection in {db_name}",
            tag="create_coll_dialog",
            modal=True,
            width=400,
            height=250,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 250) // 2
            ],
            no_resize=True
        ):
            dpg.add_text("Collection Name")
            dpg.add_input_text(tag="create_coll_name", width=-1, hint="my_collection")
            
            dpg.add_spacer(height=10)
            
            dpg.add_checkbox(label="Capped Collection", tag="create_coll_capped", callback=self._toggle_capped_options)
            
            with dpg.group(tag="capped_options", show=False):
                dpg.add_spacer(height=5)
                dpg.add_text("Size (bytes)")
                dpg.add_input_int(tag="create_coll_size", width=-1, default_value=1048576, min_value=1)
                dpg.add_text("Max Documents (optional)")
                dpg.add_input_int(tag="create_coll_max", width=-1, default_value=0, min_value=0)
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("create_coll_dialog")
                )
                dpg.add_spacer(width=10)
                create_btn = dpg.add_button(
                    label="Create",
                    width=80,
                    callback=lambda: self._create_collection(db_name)
                )
                dpg.bind_item_theme(create_btn, get_theme_manager().get_button_theme("primary"))
    
    def _toggle_capped_options(self, sender, app_data):
        """Toggle capped collection options visibility."""
        dpg.configure_item("capped_options", show=app_data)
    
    def _create_collection(self, db_name: str):
        """Create a new collection."""
        coll_name = dpg.get_value("create_coll_name").strip()
        capped = dpg.get_value("create_coll_capped")
        size = dpg.get_value("create_coll_size") if capped else None
        max_docs = dpg.get_value("create_coll_max") if capped else None
        
        if not coll_name:
            toast_error("Collection name is required")
            return
        
        def do_create():
            return self.client.create_collection(db_name, coll_name, capped, size, max_docs or None)
        
        def on_success(result):
            if result:
                toast_success(f"Collection '{coll_name}' created")
                dpg.delete_item("create_coll_dialog")
                self._refresh_database(db_name)
            else:
                toast_error(f"Failed: {self.client.last_error}")
        
        get_task_executor().submit(do_create, on_success=on_success)
    
    def _confirm_drop_database(self, db_name: str):
        """Show confirmation dialog for dropping database."""
        if dpg.does_item_exist("drop_db_dialog"):
            dpg.delete_item("drop_db_dialog")
        
        with dpg.window(
            label="Drop Database",
            tag="drop_db_dialog",
            modal=True,
            width=400,
            height=150,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 150) // 2
            ],
            no_resize=True
        ):
            dpg.add_text(f"Are you sure you want to drop database '{db_name}'?")
            dpg.add_text("This will delete ALL collections and data!", color=(220, 60, 60, 255))
            dpg.add_text("This action cannot be undone.", color=(128, 128, 135, 255))
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("drop_db_dialog")
                )
                dpg.add_spacer(width=10)
                drop_btn = dpg.add_button(
                    label="Drop",
                    width=80,
                    callback=lambda: self._drop_database(db_name)
                )
                dpg.bind_item_theme(drop_btn, get_theme_manager().get_button_theme("danger"))
    
    def _drop_database(self, db_name: str):
        """Drop a database."""
        def do_drop():
            return self.client.drop_database(db_name)
        
        def on_success(result):
            if result:
                toast_success(f"Database '{db_name}' dropped")
                dpg.delete_item("drop_db_dialog")
                self.refresh()
            else:
                toast_error(f"Failed: {self.client.last_error}")
        
        get_task_executor().submit(do_drop, on_success=on_success)
    
    def _confirm_drop_collection(self, db_name: str, coll_name: str):
        """Show confirmation dialog for dropping collection."""
        if dpg.does_item_exist("drop_coll_dialog"):
            dpg.delete_item("drop_coll_dialog")
        
        with dpg.window(
            label="Drop Collection",
            tag="drop_coll_dialog",
            modal=True,
            width=400,
            height=130,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 130) // 2
            ],
            no_resize=True
        ):
            dpg.add_text(f"Drop collection '{coll_name}' from '{db_name}'?")
            dpg.add_text("This action cannot be undone.", color=(128, 128, 135, 255))
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("drop_coll_dialog")
                )
                dpg.add_spacer(width=10)
                drop_btn = dpg.add_button(
                    label="Drop",
                    width=80,
                    callback=lambda: self._drop_collection(db_name, coll_name)
                )
                dpg.bind_item_theme(drop_btn, get_theme_manager().get_button_theme("danger"))
    
    def _drop_collection(self, db_name: str, coll_name: str):
        """Drop a collection."""
        def do_drop():
            return self.client.drop_collection(db_name, coll_name)
        
        def on_success(result):
            if result:
                toast_success(f"Collection '{coll_name}' dropped")
                dpg.delete_item("drop_coll_dialog")
                self._refresh_database(db_name)
            else:
                toast_error(f"Failed: {self.client.last_error}")
        
        get_task_executor().submit(do_drop, on_success=on_success)
    
    def _show_rename_collection_dialog(self, db_name: str, coll_name: str):
        """Show dialog to rename collection."""
        if dpg.does_item_exist("rename_coll_dialog"):
            dpg.delete_item("rename_coll_dialog")
        
        with dpg.window(
            label=f"Rename Collection",
            tag="rename_coll_dialog",
            modal=True,
            width=400,
            height=130,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 130) // 2
            ],
            no_resize=True
        ):
            dpg.add_text(f"Rename '{coll_name}' to:")
            dpg.add_input_text(tag="rename_coll_new_name", width=-1, default_value=coll_name)
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("rename_coll_dialog")
                )
                dpg.add_spacer(width=10)
                rename_btn = dpg.add_button(
                    label="Rename",
                    width=80,
                    callback=lambda: self._rename_collection(db_name, coll_name)
                )
                dpg.bind_item_theme(rename_btn, get_theme_manager().get_button_theme("primary"))
    
    def _rename_collection(self, db_name: str, old_name: str):
        """Rename a collection."""
        new_name = dpg.get_value("rename_coll_new_name").strip()
        
        if not new_name or new_name == old_name:
            dpg.delete_item("rename_coll_dialog")
            return
        
        def do_rename():
            return self.client.rename_collection(db_name, old_name, new_name)
        
        def on_success(result):
            if result:
                toast_success(f"Collection renamed to '{new_name}'")
                dpg.delete_item("rename_coll_dialog")
                self._refresh_database(db_name)
            else:
                toast_error(f"Failed: {self.client.last_error}")
        
        get_task_executor().submit(do_rename, on_success=on_success)
    
    def _clone_collection(self, db_name: str, coll_name: str):
        """Clone a collection."""
        new_name = f"{coll_name}_copy"
        
        def do_clone():
            # Use aggregation to clone
            pipeline = [{"$out": new_name}]
            self.client.aggregate(db_name, coll_name, pipeline)
            return True
        
        def on_success(result):
            toast_success(f"Collection cloned to '{new_name}'")
            self._refresh_database(db_name)
        
        def on_error(error):
            toast_error(f"Failed to clone: {str(error)}")
        
        get_task_executor().submit(do_clone, on_success=on_success, on_error=on_error)
    
    def _show_insert_document_dialog(self, db_name: str, coll_name: str):
        """Show dialog to insert a document."""
        # This will be implemented in document_viewer.py
        toast_info("Insert document - coming soon")
    
    def _show_create_index_dialog(self, db_name: str, coll_name: str):
        """Show dialog to create an index."""
        # This will be implemented in index_manager.py
        toast_info("Create index - coming soon")
    
    def _analyze_schema(self, db_name: str, coll_name: str):
        """Analyze collection schema."""
        # This will be implemented in schema_analyzer.py
        toast_info("Schema analyzer - coming soon")
