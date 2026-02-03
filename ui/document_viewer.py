"""Document Viewer and Editor for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional, Callable, Any, Tuple
from bson import ObjectId
from db.mongo_client import MongoClientWrapper
from ui.theme import get_theme_manager, SYNTAX_COLORS
from ui.toast import toast_success, toast_error, toast_warning, toast_info
from utils.threading_utils import get_task_executor
from utils.json_helpers import (
    doc_to_json, json_to_doc, get_type_name, get_type_color,
    truncate_value, validate_json
)


class DocumentViewer:
    """Tabbed document viewer with table and JSON views."""
    
    def __init__(self, client: MongoClientWrapper, on_document_change: Optional[Callable] = None):
        """
        Initialize document viewer.
        
        Args:
            client: MongoDB client wrapper
            on_document_change: Callback when documents change
        """
        self.client = client
        self._on_document_change = on_document_change
        self._window_id: Optional[int] = None
        self._tab_bar_id: Optional[int] = None
        self._open_tabs: dict[str, int] = {}  # "db.collection" -> tab_id
        self._current_tab: Optional[str] = None
        
        # Per-tab state
        self._tab_state: dict[str, dict] = {}  # "db.collection" -> state
    
    def get_current_context(self) -> Tuple[Optional[str], Optional[str]]:
        """Get the current database and collection."""
        if self._current_tab and self._current_tab in self._tab_state:
            state = self._tab_state[self._current_tab]
            return state.get("database"), state.get("collection")
        return None, None
    
    def refresh(self):
        """Refresh the current tab."""
        if self._current_tab:
            self._refresh_tab(self._current_tab)
    
    def load_collection(self, database: str, collection: str):
        """Load a collection (alias for open_collection)."""
        self.open_collection(database, collection)
    
    def create(self, parent: Optional[int] = None) -> int:
        """Create the document viewer panel."""
        with dpg.child_window(
            parent=parent,
            autosize_x=True,
            autosize_y=True,
            border=False,
            tag="document_viewer_panel"
        ) as self._window_id:
            # Tab bar for open collections
            with dpg.tab_bar(
                tag="document_tabs",
                reorderable=True,
                callback=self._on_tab_change
            ) as self._tab_bar_id:
                # Welcome tab
                with dpg.tab(label="Welcome", tag="welcome_tab"):
                    with dpg.child_window(autosize_x=True, autosize_y=True, border=False):
                        dpg.add_spacer(height=50)
                        dpg.add_text("Welcome to MongoDB Explorer", color=(200, 200, 200, 255))
                        dpg.add_spacer(height=20)
                        dpg.add_text("Select a collection from the tree to view documents", color=(128, 128, 135, 255))
                        dpg.add_spacer(height=30)
                        dpg.add_text("Quick Actions:", color=(200, 200, 200, 255))
                        dpg.add_spacer(height=10)
                        with dpg.group(horizontal=True):
                            dpg.add_spacer(width=20)
                            dpg.add_button(label="New Connection (Ctrl+N)", width=200)
                        dpg.add_spacer(height=5)
                        with dpg.group(horizontal=True):
                            dpg.add_spacer(width=20)
                            dpg.add_button(label="Open Query Console (F2)", width=200)
        
        return self._window_id
    
    def open_collection(self, database: str, collection: str):
        """Open a collection in a new tab or switch to existing tab."""
        tab_key = f"{database}.{collection}"
        
        if tab_key in self._open_tabs:
            # Switch to existing tab
            dpg.set_value(self._tab_bar_id, self._open_tabs[tab_key])
            self._current_tab = tab_key
            return
        
        # Create new tab
        self._create_collection_tab(database, collection)
        self._current_tab = tab_key
        
        # Load documents
        self._load_documents(database, collection)
    
    def _create_collection_tab(self, database: str, collection: str):
        """Create a new tab for a collection."""
        tab_key = f"{database}.{collection}"
        tab_tag = f"tab_{tab_key}"
        
        # Initialize tab state
        self._tab_state[tab_key] = {
            "database": database,
            "collection": collection,
            "documents": [],
            "total_count": 0,
            "page": 0,
            "page_size": 50,
            "filter": {},
            "sort": [("_id", -1)],
            "view_mode": "table",  # "table" or "json"
            "selected_docs": set(),
            "loading": False,
        }
        
        with dpg.tab(
            label=f"{collection}",
            parent=self._tab_bar_id,
            tag=tab_tag,
            closable=True,
            on_close=lambda: self._close_tab(tab_key)
        ) as tab_id:
            self._open_tabs[tab_key] = tab_id
            
            with dpg.child_window(autosize_x=True, autosize_y=True, border=False):
                # Toolbar
                self._create_toolbar(tab_key)
                
                dpg.add_separator()
                
                # Filter bar
                self._create_filter_bar(tab_key)
                
                dpg.add_spacer(height=5)
                
                # Document content area
                with dpg.child_window(
                    tag=f"doc_content_{tab_key}",
                    autosize_x=True,
                    autosize_y=True,
                    border=False
                ):
                    # Table view (default)
                    self._create_table_view(tab_key)
                    
                    # JSON view (hidden initially)
                    self._create_json_view(tab_key)
                
                # Pagination footer
                self._create_pagination(tab_key)
        
        # Tooltip for tab
        with dpg.tooltip(tab_id):
            dpg.add_text(f"Database: {database}")
            dpg.add_text(f"Collection: {collection}")
    
    def _create_toolbar(self, tab_key: str):
        """Create the toolbar for a tab."""
        with dpg.group(horizontal=True, tag=f"toolbar_{tab_key}"):
            # View mode toggle
            dpg.add_text("View:")
            dpg.add_radio_button(
                items=["Table", "JSON"],
                tag=f"view_mode_{tab_key}",
                default_value="Table",
                horizontal=True,
                callback=lambda s, a: self._toggle_view_mode(tab_key, a)
            )
            
            dpg.add_spacer(width=20)
            
            # Actions
            refresh_btn = dpg.add_button(
                label="↻ Refresh",
                callback=lambda: self._refresh_tab(tab_key)
            )
            with dpg.tooltip(refresh_btn):
                dpg.add_text("Refresh documents (F5)")
            
            dpg.add_spacer(width=10)
            
            add_btn = dpg.add_button(
                label="+ Add Document",
                callback=lambda: self._show_add_document_dialog(tab_key)
            )
            dpg.bind_item_theme(add_btn, get_theme_manager().get_button_theme("primary"))
            
            dpg.add_spacer(width=10)
            
            delete_btn = dpg.add_button(
                label="Delete Selected",
                tag=f"delete_btn_{tab_key}",
                callback=lambda: self._delete_selected(tab_key),
                enabled=False
            )
            dpg.bind_item_theme(delete_btn, get_theme_manager().get_button_theme("danger"))
            
            dpg.add_spacer(width=-1)
            
            # Document count
            dpg.add_text("Documents:", color=(128, 128, 135, 255))
            dpg.add_text("0", tag=f"doc_count_{tab_key}")
            
            dpg.add_spacer(width=20)
            
            # Loading indicator
            dpg.add_loading_indicator(
                tag=f"loading_{tab_key}",
                style=0,
                radius=3,
                show=False
            )
    
    def _create_filter_bar(self, tab_key: str):
        """Create the filter/query bar."""
        with dpg.group(horizontal=True, tag=f"filter_bar_{tab_key}"):
            dpg.add_text("Filter:")
            dpg.add_input_text(
                tag=f"filter_input_{tab_key}",
                hint='{ "field": "value" }',
                width=400,
                on_enter=True,
                callback=lambda s, a: self._apply_filter(tab_key)
            )
            
            dpg.add_button(
                label="Apply",
                callback=lambda: self._apply_filter(tab_key)
            )
            
            dpg.add_button(
                label="Clear",
                callback=lambda: self._clear_filter(tab_key)
            )
            
            dpg.add_spacer(width=20)
            
            dpg.add_text("Sort:", color=(128, 128, 135, 255))
            dpg.add_combo(
                tag=f"sort_field_{tab_key}",
                items=["_id"],
                default_value="_id",
                width=150,
                callback=lambda s, a: self._apply_sort(tab_key)
            )
            dpg.add_combo(
                tag=f"sort_order_{tab_key}",
                items=["Descending", "Ascending"],
                default_value="Descending",
                width=100,
                callback=lambda s, a: self._apply_sort(tab_key)
            )
    
    def _create_table_view(self, tab_key: str):
        """Create the table view for documents."""
        with dpg.child_window(
            tag=f"table_view_{tab_key}",
            autosize_x=True,
            autosize_y=True,
            border=False
        ):
            # Table will be populated dynamically
            with dpg.table(
                tag=f"doc_table_{tab_key}",
                header_row=True,
                resizable=True,
                reorderable=True,
                hideable=True,
                sortable=True,
                borders_innerH=True,
                borders_outerH=True,
                borders_innerV=True,
                borders_outerV=True,
                row_background=True,
                scrollX=True,
                scrollY=True,
                freeze_rows=1,
                freeze_columns=1,
                policy=dpg.mvTable_SizingStretchProp,
                callback=lambda s, a: self._on_table_sort(tab_key, a)
            ):
                # Checkbox column
                dpg.add_table_column(label="", width_fixed=True, init_width_or_weight=30, no_sort=True)
                # _id column
                dpg.add_table_column(label="_id", width_fixed=True, init_width_or_weight=220)
                # Placeholder for dynamic columns
                dpg.add_table_column(label="(loading...)", tag=f"placeholder_col_{tab_key}")
    
    def _create_json_view(self, tab_key: str):
        """Create the JSON tree view for documents."""
        with dpg.child_window(
            tag=f"json_view_{tab_key}",
            autosize_x=True,
            autosize_y=True,
            border=False,
            show=False
        ):
            # JSON tree container
            with dpg.child_window(
                tag=f"json_tree_{tab_key}",
                autosize_x=True,
                autosize_y=True,
                border=True
            ):
                dpg.add_text("Select documents to view JSON", color=(128, 128, 135, 255))
    
    def _create_pagination(self, tab_key: str):
        """Create pagination controls."""
        with dpg.group(horizontal=True, tag=f"pagination_{tab_key}"):
            dpg.add_spacer(width=-1)
            
            dpg.add_button(
                label="◀◀",
                tag=f"first_page_{tab_key}",
                width=35,
                callback=lambda: self._go_to_page(tab_key, 0)
            )
            dpg.add_button(
                label="◀",
                tag=f"prev_page_{tab_key}",
                width=35,
                callback=lambda: self._go_to_page(tab_key, self._tab_state[tab_key]["page"] - 1)
            )
            
            dpg.add_spacer(width=10)
            dpg.add_text("Page", color=(128, 128, 135, 255))
            dpg.add_input_int(
                tag=f"page_input_{tab_key}",
                default_value=1,
                width=60,
                min_value=1,
                callback=lambda s, a: self._go_to_page(tab_key, a - 1)
            )
            dpg.add_text("of", color=(128, 128, 135, 255))
            dpg.add_text("1", tag=f"total_pages_{tab_key}")
            dpg.add_spacer(width=10)
            
            dpg.add_button(
                label="▶",
                tag=f"next_page_{tab_key}",
                width=35,
                callback=lambda: self._go_to_page(tab_key, self._tab_state[tab_key]["page"] + 1)
            )
            dpg.add_button(
                label="▶▶",
                tag=f"last_page_{tab_key}",
                width=35,
                callback=lambda: self._go_to_last_page(tab_key)
            )
            
            dpg.add_spacer(width=20)
            
            dpg.add_text("Per page:", color=(128, 128, 135, 255))
            dpg.add_combo(
                tag=f"page_size_{tab_key}",
                items=["25", "50", "100", "250", "500"],
                default_value="50",
                width=70,
                callback=lambda s, a: self._change_page_size(tab_key, int(a))
            )
            
            dpg.add_spacer(width=-1)
    
    def _load_documents(self, database: str, collection: str):
        """Load documents for a collection."""
        tab_key = f"{database}.{collection}"
        state = self._tab_state.get(tab_key)
        
        if not state or state["loading"]:
            return
        
        state["loading"] = True
        
        # Show loading
        if dpg.does_item_exist(f"loading_{tab_key}"):
            dpg.configure_item(f"loading_{tab_key}", show=True)
        
        def do_load():
            return self.client.find_documents(
                database,
                collection,
                filter=state["filter"],
                sort=state["sort"],
                skip=state["page"] * state["page_size"],
                limit=state["page_size"]
            )
        
        def on_success(result):
            documents, total = result
            state["documents"] = documents
            state["total_count"] = total
            self._render_documents(tab_key)
            self._update_pagination(tab_key)
            self._update_sort_fields(tab_key)
        
        def on_error(error):
            toast_error(f"Failed to load documents: {str(error)}")
        
        def on_complete():
            state["loading"] = False
            if dpg.does_item_exist(f"loading_{tab_key}"):
                dpg.configure_item(f"loading_{tab_key}", show=False)
        
        get_task_executor().submit(
            do_load,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _render_documents(self, tab_key: str):
        """Render documents in the table."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        documents = state["documents"]
        table_tag = f"doc_table_{tab_key}"
        
        # Update document count
        if dpg.does_item_exist(f"doc_count_{tab_key}"):
            dpg.set_value(f"doc_count_{tab_key}", f"{state['total_count']:,}")
        
        # Clear existing table
        if dpg.does_item_exist(table_tag):
            dpg.delete_item(table_tag)
        
        # Get all unique fields from documents
        all_fields = set()
        for doc in documents:
            all_fields.update(doc.keys())
        all_fields.discard("_id")  # _id is always first
        fields = ["_id"] + sorted(all_fields)
        
        # Recreate table with dynamic columns
        parent = f"table_view_{tab_key}"
        with dpg.table(
            tag=table_tag,
            parent=parent,
            header_row=True,
            resizable=True,
            reorderable=True,
            hideable=True,
            sortable=True,
            borders_innerH=True,
            borders_outerH=True,
            borders_innerV=True,
            borders_outerV=True,
            row_background=True,
            scrollX=True,
            scrollY=True,
            freeze_rows=1,
            freeze_columns=2,
            policy=dpg.mvTable_SizingStretchProp,
            callback=lambda s, a: self._on_table_sort(tab_key, a)
        ):
            # Checkbox column
            dpg.add_table_column(label="☐", width_fixed=True, init_width_or_weight=30, no_sort=True)
            
            # Field columns
            for field in fields:
                width = 220 if field == "_id" else 150
                dpg.add_table_column(label=field, init_width_or_weight=width)
            
            # Actions column
            dpg.add_table_column(label="Actions", width_fixed=True, init_width_or_weight=80, no_sort=True)
            
            # Render rows
            for doc in documents:
                doc_id = str(doc.get("_id", ""))
                row_tag = f"row_{tab_key}_{doc_id}"
                
                with dpg.table_row(tag=row_tag):
                    # Checkbox
                    dpg.add_checkbox(
                        tag=f"check_{tab_key}_{doc_id}",
                        callback=lambda s, a, u: self._on_doc_select(u[0], u[1], a),
                        user_data=(tab_key, doc_id)
                    )
                    
                    # Field values
                    for field in fields:
                        value = doc.get(field)
                        type_name = get_type_name(value)
                        color = get_type_color(type_name)
                        
                        display_value = truncate_value(value, 50)
                        
                        cell_text = dpg.add_text(display_value, color=color)
                        
                        # Tooltip for full value
                        with dpg.tooltip(cell_text):
                            dpg.add_text(f"Type: {type_name}")
                            dpg.add_text(truncate_value(value, 500))
                    
                    # Actions
                    with dpg.group(horizontal=True):
                        edit_btn = dpg.add_button(
                            label="✎",
                            width=25,
                            callback=lambda s, a, u: self._show_edit_document_dialog(u[0], u[1]),
                            user_data=(tab_key, doc)
                        )
                        with dpg.tooltip(edit_btn):
                            dpg.add_text("Edit document")
                        
                        del_btn = dpg.add_button(
                            label="×",
                            width=25,
                            callback=lambda s, a, u: self._confirm_delete_document(u[0], u[1]),
                            user_data=(tab_key, doc)
                        )
                        with dpg.tooltip(del_btn):
                            dpg.add_text("Delete document")
    
    def _update_pagination(self, tab_key: str):
        """Update pagination controls."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        total = state["total_count"]
        page_size = state["page_size"]
        current_page = state["page"]
        total_pages = max(1, (total + page_size - 1) // page_size)
        
        # Update page display
        if dpg.does_item_exist(f"page_input_{tab_key}"):
            dpg.set_value(f"page_input_{tab_key}", current_page + 1)
        
        if dpg.does_item_exist(f"total_pages_{tab_key}"):
            dpg.set_value(f"total_pages_{tab_key}", str(total_pages))
        
        # Enable/disable buttons
        at_first = current_page == 0
        at_last = current_page >= total_pages - 1
        
        if dpg.does_item_exist(f"first_page_{tab_key}"):
            dpg.configure_item(f"first_page_{tab_key}", enabled=not at_first)
        if dpg.does_item_exist(f"prev_page_{tab_key}"):
            dpg.configure_item(f"prev_page_{tab_key}", enabled=not at_first)
        if dpg.does_item_exist(f"next_page_{tab_key}"):
            dpg.configure_item(f"next_page_{tab_key}", enabled=not at_last)
        if dpg.does_item_exist(f"last_page_{tab_key}"):
            dpg.configure_item(f"last_page_{tab_key}", enabled=not at_last)
    
    def _update_sort_fields(self, tab_key: str):
        """Update the sort field dropdown with available fields."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        # Get all fields from documents
        all_fields = set(["_id"])
        for doc in state["documents"]:
            all_fields.update(doc.keys())
        
        if dpg.does_item_exist(f"sort_field_{tab_key}"):
            dpg.configure_item(f"sort_field_{tab_key}", items=sorted(all_fields))
    
    def _on_tab_change(self, sender, app_data):
        """Handle tab change."""
        # app_data is the tab that was switched to
        for tab_key, tab_id in self._open_tabs.items():
            if tab_id == app_data:
                self._current_tab = tab_key
                break
    
    def _close_tab(self, tab_key: str):
        """Close a collection tab."""
        tab_tag = f"tab_{tab_key}"
        if dpg.does_item_exist(tab_tag):
            dpg.delete_item(tab_tag)
        
        if tab_key in self._open_tabs:
            del self._open_tabs[tab_key]
        if tab_key in self._tab_state:
            del self._tab_state[tab_key]
        
        if self._current_tab == tab_key:
            self._current_tab = None
    
    def _refresh_tab(self, tab_key: str):
        """Refresh the current tab."""
        state = self._tab_state.get(tab_key)
        if state:
            self._load_documents(state["database"], state["collection"])
    
    def _toggle_view_mode(self, tab_key: str, mode: str):
        """Toggle between table and JSON view."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        state["view_mode"] = mode.lower()
        
        table_visible = mode == "Table"
        json_visible = mode == "JSON"
        
        if dpg.does_item_exist(f"table_view_{tab_key}"):
            dpg.configure_item(f"table_view_{tab_key}", show=table_visible)
        if dpg.does_item_exist(f"json_view_{tab_key}"):
            dpg.configure_item(f"json_view_{tab_key}", show=json_visible)
        
        if json_visible:
            self._render_json_view(tab_key)
    
    def _render_json_view(self, tab_key: str):
        """Render the JSON tree view."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        container = f"json_tree_{tab_key}"
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)
        
        documents = state["documents"]
        
        if not documents:
            dpg.add_text("No documents", parent=container, color=(128, 128, 135, 255))
            return
        
        for i, doc in enumerate(documents):
            doc_id = str(doc.get("_id", f"doc_{i}"))
            
            with dpg.tree_node(label=f"Document: {doc_id}", parent=container, default_open=i == 0):
                # Add JSON text
                json_text = doc_to_json(doc, indent=2)
                dpg.add_input_text(
                    default_value=json_text,
                    multiline=True,
                    readonly=True,
                    width=-1,
                    height=200,
                    tab_input=True
                )
    
    def _apply_filter(self, tab_key: str):
        """Apply the filter query."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        filter_text = dpg.get_value(f"filter_input_{tab_key}").strip()
        
        if not filter_text:
            state["filter"] = {}
        else:
            try:
                state["filter"] = json_to_doc(filter_text)
            except Exception as e:
                toast_error(f"Invalid filter: {str(e)}")
                return
        
        state["page"] = 0
        self._load_documents(state["database"], state["collection"])
    
    def _clear_filter(self, tab_key: str):
        """Clear the filter."""
        if dpg.does_item_exist(f"filter_input_{tab_key}"):
            dpg.set_value(f"filter_input_{tab_key}", "")
        
        state = self._tab_state.get(tab_key)
        if state:
            state["filter"] = {}
            state["page"] = 0
            self._load_documents(state["database"], state["collection"])
    
    def _apply_sort(self, tab_key: str):
        """Apply sort settings."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        field = dpg.get_value(f"sort_field_{tab_key}")
        order = dpg.get_value(f"sort_order_{tab_key}")
        direction = -1 if order == "Descending" else 1
        
        state["sort"] = [(field, direction)]
        state["page"] = 0
        self._load_documents(state["database"], state["collection"])
    
    def _on_table_sort(self, tab_key: str, sort_specs):
        """Handle table column sort click."""
        # sort_specs contains column and direction info
        pass  # Using combo dropdowns instead
    
    def _go_to_page(self, tab_key: str, page: int):
        """Go to a specific page."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        total_pages = max(1, (state["total_count"] + state["page_size"] - 1) // state["page_size"])
        page = max(0, min(page, total_pages - 1))
        
        if page != state["page"]:
            state["page"] = page
            self._load_documents(state["database"], state["collection"])
    
    def _go_to_last_page(self, tab_key: str):
        """Go to the last page."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        total_pages = max(1, (state["total_count"] + state["page_size"] - 1) // state["page_size"])
        self._go_to_page(tab_key, total_pages - 1)
    
    def _change_page_size(self, tab_key: str, page_size: int):
        """Change the page size."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        state["page_size"] = page_size
        state["page"] = 0
        self._load_documents(state["database"], state["collection"])
    
    def _on_doc_select(self, tab_key: str, doc_id: str, selected: bool):
        """Handle document selection."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        if selected:
            state["selected_docs"].add(doc_id)
        else:
            state["selected_docs"].discard(doc_id)
        
        # Enable/disable delete button
        has_selection = len(state["selected_docs"]) > 0
        if dpg.does_item_exist(f"delete_btn_{tab_key}"):
            dpg.configure_item(f"delete_btn_{tab_key}", enabled=has_selection)
    
    def _delete_selected(self, tab_key: str):
        """Delete selected documents."""
        state = self._tab_state.get(tab_key)
        if not state or not state["selected_docs"]:
            return
        
        count = len(state["selected_docs"])
        self._confirm_delete_multiple(tab_key, count)
    
    def _show_add_document_dialog(self, tab_key: str):
        """Show dialog to add a new document."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        if dpg.does_item_exist("add_doc_dialog"):
            dpg.delete_item("add_doc_dialog")
        
        with dpg.window(
            label=f"Add Document to {state['collection']}",
            tag="add_doc_dialog",
            modal=True,
            width=600,
            height=450,
            pos=[
                (dpg.get_viewport_width() - 600) // 2,
                (dpg.get_viewport_height() - 450) // 2
            ],
            no_resize=False
        ):
            dpg.add_text("Enter document JSON:")
            dpg.add_input_text(
                tag="add_doc_json",
                multiline=True,
                width=-1,
                height=320,
                default_value='{\n  \n}',
                tab_input=True
            )
            
            dpg.add_text("", tag="add_doc_error", color=(220, 60, 60, 255))
            
            dpg.add_spacer(height=10)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("add_doc_dialog")
                )
                dpg.add_spacer(width=10)
                add_btn = dpg.add_button(
                    label="Insert",
                    width=80,
                    callback=lambda: self._insert_document(tab_key)
                )
                dpg.bind_item_theme(add_btn, get_theme_manager().get_button_theme("primary"))
    
    def _insert_document(self, tab_key: str):
        """Insert a new document."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        json_text = dpg.get_value("add_doc_json")
        
        is_valid, error = validate_json(json_text)
        if not is_valid:
            dpg.set_value("add_doc_error", error)
            return
        
        try:
            doc = json_to_doc(json_text)
        except Exception as e:
            dpg.set_value("add_doc_error", str(e))
            return
        
        def do_insert():
            return self.client.insert_document(state["database"], state["collection"], doc)
        
        def on_success(result):
            if result:
                toast_success(f"Document inserted with _id: {result}")
                dpg.delete_item("add_doc_dialog")
                self._refresh_tab(tab_key)
            else:
                dpg.set_value("add_doc_error", f"Insert failed: {self.client.last_error}")
        
        def on_error(error):
            dpg.set_value("add_doc_error", str(error))
        
        get_task_executor().submit(do_insert, on_success=on_success, on_error=on_error)
    
    def _show_edit_document_dialog(self, tab_key: str, doc: dict):
        """Show dialog to edit a document."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        if dpg.does_item_exist("edit_doc_dialog"):
            dpg.delete_item("edit_doc_dialog")
        
        doc_id = doc.get("_id")
        json_text = doc_to_json(doc, indent=2)
        
        with dpg.window(
            label=f"Edit Document",
            tag="edit_doc_dialog",
            modal=True,
            width=600,
            height=480,
            pos=[
                (dpg.get_viewport_width() - 600) // 2,
                (dpg.get_viewport_height() - 480) // 2
            ],
            no_resize=False
        ):
            dpg.add_text(f"_id: {doc_id}", color=(128, 128, 135, 255))
            dpg.add_spacer(height=5)
            
            dpg.add_text("Edit document JSON:")
            dpg.add_input_text(
                tag="edit_doc_json",
                multiline=True,
                width=-1,
                height=340,
                default_value=json_text,
                tab_input=True
            )
            
            dpg.add_text("", tag="edit_doc_error", color=(220, 60, 60, 255))
            
            dpg.add_spacer(height=10)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("edit_doc_dialog")
                )
                dpg.add_spacer(width=10)
                save_btn = dpg.add_button(
                    label="Save",
                    width=80,
                    callback=lambda: self._update_document(tab_key, doc_id)
                )
                dpg.bind_item_theme(save_btn, get_theme_manager().get_button_theme("primary"))
    
    def _update_document(self, tab_key: str, doc_id):
        """Update a document."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        json_text = dpg.get_value("edit_doc_json")
        
        is_valid, error = validate_json(json_text)
        if not is_valid:
            dpg.set_value("edit_doc_error", error)
            return
        
        try:
            doc = json_to_doc(json_text)
            # Remove _id if present (can't update _id)
            doc.pop("_id", None)
        except Exception as e:
            dpg.set_value("edit_doc_error", str(e))
            return
        
        def do_update():
            return self.client.replace_document(
                state["database"],
                state["collection"],
                {"_id": doc_id},
                {**doc, "_id": doc_id}
            )
        
        def on_success(result):
            if result >= 0:
                toast_success("Document updated")
                dpg.delete_item("edit_doc_dialog")
                self._refresh_tab(tab_key)
            else:
                dpg.set_value("edit_doc_error", f"Update failed: {self.client.last_error}")
        
        def on_error(error):
            dpg.set_value("edit_doc_error", str(error))
        
        get_task_executor().submit(do_update, on_success=on_success, on_error=on_error)
    
    def _confirm_delete_document(self, tab_key: str, doc: dict):
        """Confirm deletion of a single document."""
        doc_id = doc.get("_id")
        
        if dpg.does_item_exist("delete_doc_dialog"):
            dpg.delete_item("delete_doc_dialog")
        
        with dpg.window(
            label="Delete Document",
            tag="delete_doc_dialog",
            modal=True,
            width=400,
            height=120,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 120) // 2
            ],
            no_resize=True
        ):
            dpg.add_text(f"Delete document with _id: {doc_id}?")
            dpg.add_text("This action cannot be undone.", color=(128, 128, 135, 255))
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("delete_doc_dialog")
                )
                dpg.add_spacer(width=10)
                del_btn = dpg.add_button(
                    label="Delete",
                    width=80,
                    callback=lambda: self._delete_document(tab_key, doc_id)
                )
                dpg.bind_item_theme(del_btn, get_theme_manager().get_button_theme("danger"))
    
    def _delete_document(self, tab_key: str, doc_id):
        """Delete a single document."""
        state = self._tab_state.get(tab_key)
        if not state:
            return
        
        def do_delete():
            return self.client.delete_document(
                state["database"],
                state["collection"],
                {"_id": doc_id}
            )
        
        def on_success(result):
            if result > 0:
                toast_success("Document deleted")
                dpg.delete_item("delete_doc_dialog")
                self._refresh_tab(tab_key)
            else:
                toast_error(f"Delete failed: {self.client.last_error}")
        
        get_task_executor().submit(do_delete, on_success=on_success)
    
    def _confirm_delete_multiple(self, tab_key: str, count: int):
        """Confirm deletion of multiple documents."""
        if dpg.does_item_exist("delete_multi_dialog"):
            dpg.delete_item("delete_multi_dialog")
        
        with dpg.window(
            label="Delete Documents",
            tag="delete_multi_dialog",
            modal=True,
            width=400,
            height=120,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 120) // 2
            ],
            no_resize=True
        ):
            dpg.add_text(f"Delete {count} selected document(s)?")
            dpg.add_text("This action cannot be undone.", color=(128, 128, 135, 255))
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("delete_multi_dialog")
                )
                dpg.add_spacer(width=10)
                del_btn = dpg.add_button(
                    label="Delete All",
                    width=100,
                    callback=lambda: self._delete_multiple_documents(tab_key)
                )
                dpg.bind_item_theme(del_btn, get_theme_manager().get_button_theme("danger"))
    
    def _delete_multiple_documents(self, tab_key: str):
        """Delete multiple selected documents."""
        state = self._tab_state.get(tab_key)
        if not state or not state["selected_docs"]:
            return
        
        doc_ids = list(state["selected_docs"])
        
        # Convert string IDs back to ObjectId where applicable
        from bson import ObjectId
        converted_ids = []
        for doc_id in doc_ids:
            try:
                converted_ids.append(ObjectId(doc_id))
            except:
                converted_ids.append(doc_id)
        
        def do_delete():
            return self.client.delete_many_documents(
                state["database"],
                state["collection"],
                {"_id": {"$in": converted_ids}}
            )
        
        def on_success(result):
            toast_success(f"Deleted {result} document(s)")
            state["selected_docs"].clear()
            dpg.delete_item("delete_multi_dialog")
            self._refresh_tab(tab_key)
        
        get_task_executor().submit(do_delete, on_success=on_success)
