"""Query Console for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional, Callable
import time
from datetime import datetime

from db.mongo_client import MongoClientWrapper
from db.config_store import get_config_store
from models.connection import QueryHistoryItem, SavedQuery
from ui.theme import get_theme_manager, SYNTAX_COLORS
from ui.toast import toast_success, toast_error, toast_warning, toast_info
from utils.threading_utils import get_task_executor
from utils.json_helpers import doc_to_json, json_to_doc, validate_json, truncate_value


class QueryConsole:
    """Query console for running find/aggregate queries."""
    
    def __init__(self, client: MongoClientWrapper, connection_id: int):
        """
        Initialize query console.
        
        Args:
            client: MongoDB client wrapper
            connection_id: ID of the current connection for history
        """
        self.client = client
        self.connection_id = connection_id
        self._window_id: Optional[int] = None
        self._current_database: Optional[str] = None
        self._current_collection: Optional[str] = None
        self._executing = False
        self._last_query_time: float = 0
    
    def create(self, parent: Optional[int] = None) -> int:
        """Create the query console panel."""
        with dpg.child_window(
            parent=parent,
            autosize_x=True,
            autosize_y=True,
            border=True,
            tag="query_console_panel"
        ) as self._window_id:
            # Header
            with dpg.group(horizontal=True):
                dpg.add_text("Query Console", color=(200, 200, 200, 255))
                
                dpg.add_spacer(width=20)
                
                # Database selector
                dpg.add_text("Database:", color=(128, 128, 135, 255))
                dpg.add_combo(
                    tag="query_db_selector",
                    items=[],
                    width=150,
                    callback=self._on_database_change
                )
                
                dpg.add_spacer(width=10)
                
                # Collection selector
                dpg.add_text("Collection:", color=(128, 128, 135, 255))
                dpg.add_combo(
                    tag="query_coll_selector",
                    items=[],
                    width=150
                )
                
                dpg.add_spacer(width=-1)
                
                # History dropdown
                dpg.add_button(
                    label="History",
                    callback=self._show_history_popup
                )
                
                dpg.add_spacer(width=10)
                
                # Saved queries dropdown
                dpg.add_button(
                    label="Saved",
                    callback=self._show_saved_queries_popup
                )
            
            dpg.add_separator()
            
            # Query type tabs
            with dpg.tab_bar(tag="query_type_tabs"):
                with dpg.tab(label="Find"):
                    self._create_find_tab()
                
                with dpg.tab(label="Aggregate"):
                    self._create_aggregate_tab()
                
                with dpg.tab(label="Update"):
                    self._create_update_tab()
                
                with dpg.tab(label="Delete"):
                    self._create_delete_tab()
            
            # Results area
            dpg.add_separator()
            
            with dpg.group(horizontal=True):
                dpg.add_text("Results", color=(200, 200, 200, 255))
                dpg.add_spacer(width=10)
                dpg.add_text("", tag="query_result_info", color=(128, 128, 135, 255))
                dpg.add_spacer(width=-1)
                dpg.add_loading_indicator(tag="query_loading", style=0, radius=3, show=False)
            
            with dpg.child_window(
                tag="query_results_container",
                autosize_x=True,
                autosize_y=True,
                border=True,
                horizontal_scrollbar=True
            ):
                dpg.add_text("Run a query to see results", tag="query_results_placeholder", color=(128, 128, 135, 255))
        
        # Load databases
        self._refresh_databases()
        
        return self._window_id
    
    def _create_find_tab(self):
        """Create the Find query tab."""
        with dpg.group():
            dpg.add_text("Filter (JSON):")
            dpg.add_input_text(
                tag="find_filter",
                hint='{ "field": "value" }',
                multiline=True,
                width=-1,
                height=60,
                tab_input=True
            )
            
            with dpg.group(horizontal=True):
                with dpg.group():
                    dpg.add_text("Projection:")
                    dpg.add_input_text(
                        tag="find_projection",
                        hint='{ "field": 1 }',
                        width=200
                    )
                
                dpg.add_spacer(width=20)
                
                with dpg.group():
                    dpg.add_text("Sort:")
                    dpg.add_input_text(
                        tag="find_sort",
                        hint='{ "field": -1 }',
                        width=150
                    )
                
                dpg.add_spacer(width=20)
                
                with dpg.group():
                    dpg.add_text("Limit:")
                    dpg.add_input_int(
                        tag="find_limit",
                        default_value=50,
                        width=80,
                        min_value=1,
                        max_value=10000
                    )
                
                dpg.add_spacer(width=20)
                
                with dpg.group():
                    dpg.add_text("Skip:")
                    dpg.add_input_int(
                        tag="find_skip",
                        default_value=0,
                        width=80,
                        min_value=0
                    )
                
                dpg.add_spacer(width=-1)
                
                execute_btn = dpg.add_button(
                    label="Execute (Ctrl+Enter)",
                    callback=self._execute_find
                )
                dpg.bind_item_theme(execute_btn, get_theme_manager().get_button_theme("primary"))
                
                dpg.add_spacer(width=10)
                
                dpg.add_button(
                    label="Explain",
                    callback=self._explain_find
                )
    
    def _create_aggregate_tab(self):
        """Create the Aggregate query tab."""
        with dpg.group():
            dpg.add_text("Pipeline (JSON array):")
            dpg.add_input_text(
                tag="aggregate_pipeline",
                hint='[\n  { "$match": { } },\n  { "$group": { "_id": "$field" } }\n]',
                multiline=True,
                width=-1,
                height=100,
                tab_input=True
            )
            
            with dpg.group(horizontal=True):
                dpg.add_checkbox(
                    label="Allow Disk Use",
                    tag="aggregate_disk_use",
                    default_value=True
                )
                
                dpg.add_spacer(width=-1)
                
                execute_btn = dpg.add_button(
                    label="Execute (Ctrl+Enter)",
                    callback=self._execute_aggregate
                )
                dpg.bind_item_theme(execute_btn, get_theme_manager().get_button_theme("primary"))
                
                dpg.add_spacer(width=10)
                
                dpg.add_button(
                    label="Explain",
                    callback=self._explain_aggregate
                )
    
    def _create_update_tab(self):
        """Create the Update query tab."""
        with dpg.group():
            with dpg.group(horizontal=True):
                with dpg.group():
                    dpg.add_text("Filter (JSON):")
                    dpg.add_input_text(
                        tag="update_filter",
                        hint='{ "field": "value" }',
                        multiline=True,
                        width=300,
                        height=80,
                        tab_input=True
                    )
                
                dpg.add_spacer(width=20)
                
                with dpg.group():
                    dpg.add_text("Update (JSON):")
                    dpg.add_input_text(
                        tag="update_doc",
                        hint='{ "$set": { "field": "new_value" } }',
                        multiline=True,
                        width=300,
                        height=80,
                        tab_input=True
                    )
            
            with dpg.group(horizontal=True):
                dpg.add_checkbox(label="Update Many", tag="update_many", default_value=False)
                dpg.add_spacer(width=20)
                dpg.add_checkbox(label="Upsert", tag="update_upsert", default_value=False)
                
                dpg.add_spacer(width=-1)
                
                execute_btn = dpg.add_button(
                    label="Execute",
                    callback=self._execute_update
                )
                dpg.bind_item_theme(execute_btn, get_theme_manager().get_button_theme("warning"))
    
    def _create_delete_tab(self):
        """Create the Delete query tab."""
        with dpg.group():
            dpg.add_text("Filter (JSON) - Documents matching this filter will be deleted:")
            dpg.add_input_text(
                tag="delete_filter",
                hint='{ "field": "value" }',
                multiline=True,
                width=-1,
                height=80,
                tab_input=True
            )
            
            dpg.add_text("⚠ Warning: This operation cannot be undone!", color=(230, 180, 30, 255))
            
            with dpg.group(horizontal=True):
                dpg.add_checkbox(label="Delete Many", tag="delete_many", default_value=False)
                
                dpg.add_spacer(width=-1)
                
                execute_btn = dpg.add_button(
                    label="Execute",
                    callback=self._execute_delete
                )
                dpg.bind_item_theme(execute_btn, get_theme_manager().get_button_theme("danger"))
    
    def _refresh_databases(self):
        """Refresh the database list."""
        def do_refresh():
            return self.client.list_databases()
        
        def on_success(databases):
            db_names = [db["name"] for db in databases]
            if dpg.does_item_exist("query_db_selector"):
                dpg.configure_item("query_db_selector", items=db_names)
                if db_names and not self._current_database:
                    dpg.set_value("query_db_selector", db_names[0])
                    self._on_database_change(None, db_names[0])
        
        get_task_executor().submit(do_refresh, on_success=on_success)
    
    def _on_database_change(self, sender, app_data):
        """Handle database selection change."""
        self._current_database = app_data
        
        # Load collections for this database
        def do_load():
            return self.client.list_collections(app_data)
        
        def on_success(collections):
            coll_names = [c["name"] for c in collections]
            if dpg.does_item_exist("query_coll_selector"):
                dpg.configure_item("query_coll_selector", items=coll_names)
                if coll_names:
                    dpg.set_value("query_coll_selector", coll_names[0])
                    self._current_collection = coll_names[0]
        
        get_task_executor().submit(do_load, on_success=on_success)
    
    def set_context(self, database: str, collection: str):
        """Set the current database and collection context."""
        self._current_database = database
        self._current_collection = collection
        
        if dpg.does_item_exist("query_db_selector"):
            dpg.set_value("query_db_selector", database)
        if dpg.does_item_exist("query_coll_selector"):
            dpg.set_value("query_coll_selector", collection)
        
        # Refresh collections for this database
        self._on_database_change(None, database)
    
    def _get_current_context(self) -> tuple[Optional[str], Optional[str]]:
        """Get current database and collection."""
        db = dpg.get_value("query_db_selector") if dpg.does_item_exist("query_db_selector") else None
        coll = dpg.get_value("query_coll_selector") if dpg.does_item_exist("query_coll_selector") else None
        return db, coll
    
    def _execute_find(self):
        """Execute a find query."""
        if self._executing:
            return
        
        db, coll = self._get_current_context()
        if not db or not coll:
            toast_warning("Please select a database and collection")
            return
        
        # Parse inputs
        filter_text = dpg.get_value("find_filter").strip() or "{}"
        projection_text = dpg.get_value("find_projection").strip() or None
        sort_text = dpg.get_value("find_sort").strip() or None
        limit = dpg.get_value("find_limit")
        skip = dpg.get_value("find_skip")
        
        try:
            filter_doc = json_to_doc(filter_text)
            projection = json_to_doc(projection_text) if projection_text else None
            sort = json_to_doc(sort_text) if sort_text else None
        except Exception as e:
            toast_error(f"Invalid JSON: {str(e)}")
            return
        
        # Convert sort dict to list of tuples
        sort_list = None
        if sort:
            sort_list = list(sort.items())
        
        self._executing = True
        self._show_loading(True)
        start_time = time.time()
        
        def do_query():
            return self.client.find_documents(
                db, coll,
                filter=filter_doc,
                projection=projection,
                sort=sort_list,
                skip=skip,
                limit=limit
            )
        
        def on_success(result):
            documents, total = result
            execution_time = (time.time() - start_time) * 1000
            self._display_results(documents, total, execution_time)
            self._save_to_history("find", filter_text, db, coll, len(documents), execution_time)
        
        def on_error(error):
            toast_error(f"Query failed: {str(error)}")
            self._display_error(str(error))
        
        def on_complete():
            self._executing = False
            self._show_loading(False)
        
        get_task_executor().submit(
            do_query,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _execute_aggregate(self):
        """Execute an aggregation pipeline."""
        if self._executing:
            return
        
        db, coll = self._get_current_context()
        if not db or not coll:
            toast_warning("Please select a database and collection")
            return
        
        pipeline_text = dpg.get_value("aggregate_pipeline").strip() or "[]"
        allow_disk_use = dpg.get_value("aggregate_disk_use")
        
        try:
            pipeline = json_to_doc(pipeline_text)
            if not isinstance(pipeline, list):
                toast_error("Pipeline must be a JSON array")
                return
        except Exception as e:
            toast_error(f"Invalid JSON: {str(e)}")
            return
        
        self._executing = True
        self._show_loading(True)
        start_time = time.time()
        
        def do_query():
            return self.client.aggregate(db, coll, pipeline, allow_disk_use)
        
        def on_success(documents):
            execution_time = (time.time() - start_time) * 1000
            self._display_results(documents, len(documents), execution_time)
            self._save_to_history("aggregate", pipeline_text, db, coll, len(documents), execution_time)
        
        def on_error(error):
            toast_error(f"Aggregation failed: {str(error)}")
            self._display_error(str(error))
        
        def on_complete():
            self._executing = False
            self._show_loading(False)
        
        get_task_executor().submit(
            do_query,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _execute_update(self):
        """Execute an update query."""
        if self._executing:
            return
        
        db, coll = self._get_current_context()
        if not db or not coll:
            toast_warning("Please select a database and collection")
            return
        
        filter_text = dpg.get_value("update_filter").strip() or "{}"
        update_text = dpg.get_value("update_doc").strip()
        update_many = dpg.get_value("update_many")
        upsert = dpg.get_value("update_upsert")
        
        if not update_text:
            toast_error("Update document is required")
            return
        
        try:
            filter_doc = json_to_doc(filter_text)
            update_doc = json_to_doc(update_text)
        except Exception as e:
            toast_error(f"Invalid JSON: {str(e)}")
            return
        
        self._executing = True
        self._show_loading(True)
        start_time = time.time()
        
        def do_update():
            if update_many:
                return self.client.update_many_documents(db, coll, filter_doc, update_doc, upsert)
            else:
                return self.client.update_document(db, coll, filter_doc, update_doc, upsert)
        
        def on_success(modified_count):
            execution_time = (time.time() - start_time) * 1000
            toast_success(f"Updated {modified_count} document(s)")
            self._display_message(f"Modified {modified_count} document(s)", execution_time)
            self._save_to_history("update", f"filter: {filter_text}, update: {update_text}", db, coll, modified_count, execution_time)
        
        def on_error(error):
            toast_error(f"Update failed: {str(error)}")
            self._display_error(str(error))
        
        def on_complete():
            self._executing = False
            self._show_loading(False)
        
        get_task_executor().submit(
            do_update,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _execute_delete(self):
        """Execute a delete query."""
        if self._executing:
            return
        
        db, coll = self._get_current_context()
        if not db or not coll:
            toast_warning("Please select a database and collection")
            return
        
        filter_text = dpg.get_value("delete_filter").strip() or "{}"
        delete_many = dpg.get_value("delete_many")
        
        try:
            filter_doc = json_to_doc(filter_text)
        except Exception as e:
            toast_error(f"Invalid JSON: {str(e)}")
            return
        
        # Confirm deletion
        if dpg.does_item_exist("delete_confirm"):
            dpg.delete_item("delete_confirm")
        
        with dpg.window(
            label="Confirm Delete",
            tag="delete_confirm",
            modal=True,
            width=400,
            height=130,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 130) // 2
            ],
            no_resize=True
        ):
            mode = "multiple documents" if delete_many else "one document"
            dpg.add_text(f"Delete {mode} matching the filter?")
            dpg.add_text("This action cannot be undone!", color=(220, 60, 60, 255))
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item("delete_confirm")
                )
                dpg.add_spacer(width=10)
                del_btn = dpg.add_button(
                    label="Delete",
                    width=80,
                    callback=lambda: self._do_delete(db, coll, filter_doc, filter_text, delete_many)
                )
                dpg.bind_item_theme(del_btn, get_theme_manager().get_button_theme("danger"))
    
    def _do_delete(self, db: str, coll: str, filter_doc: dict, filter_text: str, delete_many: bool):
        """Actually execute the delete."""
        dpg.delete_item("delete_confirm")
        
        self._executing = True
        self._show_loading(True)
        start_time = time.time()
        
        def do_delete():
            if delete_many:
                return self.client.delete_many_documents(db, coll, filter_doc)
            else:
                return self.client.delete_document(db, coll, filter_doc)
        
        def on_success(deleted_count):
            execution_time = (time.time() - start_time) * 1000
            toast_success(f"Deleted {deleted_count} document(s)")
            self._display_message(f"Deleted {deleted_count} document(s)", execution_time)
            self._save_to_history("delete", filter_text, db, coll, deleted_count, execution_time)
        
        def on_error(error):
            toast_error(f"Delete failed: {str(error)}")
            self._display_error(str(error))
        
        def on_complete():
            self._executing = False
            self._show_loading(False)
        
        get_task_executor().submit(
            do_delete,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _explain_find(self):
        """Explain a find query."""
        db, coll = self._get_current_context()
        if not db or not coll:
            toast_warning("Please select a database and collection")
            return
        
        filter_text = dpg.get_value("find_filter").strip() or "{}"
        
        try:
            filter_doc = json_to_doc(filter_text)
        except Exception as e:
            toast_error(f"Invalid JSON: {str(e)}")
            return
        
        self._show_loading(True)
        
        def do_explain():
            return self.client.explain(db, coll, filter_doc)
        
        def on_success(explain):
            self._display_explain(explain)
        
        def on_error(error):
            toast_error(f"Explain failed: {str(error)}")
        
        def on_complete():
            self._show_loading(False)
        
        get_task_executor().submit(
            do_explain,
            on_success=on_success,
            on_error=on_error,
            on_complete=on_complete
        )
    
    def _explain_aggregate(self):
        """Explain an aggregation pipeline."""
        toast_info("Aggregation explain coming soon")
    
    def _show_loading(self, show: bool):
        """Show/hide loading indicator."""
        if dpg.does_item_exist("query_loading"):
            dpg.configure_item("query_loading", show=show)
    
    def _display_results(self, documents: list, total: int, execution_time: float):
        """Display query results."""
        container = "query_results_container"
        
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)
        
        # Update info
        if dpg.does_item_exist("query_result_info"):
            dpg.set_value(
                "query_result_info",
                f"Showing {len(documents)} of {total} documents ({execution_time:.1f}ms)"
            )
        
        if not documents:
            dpg.add_text("No documents found", parent=container, color=(128, 128, 135, 255))
            return
        
        # Display documents as expandable JSON
        for i, doc in enumerate(documents):
            # Build a meaningful preview label
            preview_parts = []
            for k, v in doc.items():
                if k == "_id":
                    continue
                preview_parts.append(f"{k}: {truncate_value(v, 25)}")
                if len(preview_parts) >= 3:
                    break
            preview = ", ".join(preview_parts) if preview_parts else str(doc.get("_id", ""))[:40]
            label = f"Document {i + 1}:  {preview}"

            with dpg.tree_node(
                label=label,
                parent=container,
                default_open=(i < 3 and len(documents) <= 10),
            ):
                json_text = doc_to_json(doc, indent=2)
                line_count = json_text.count('\n') + 1
                text_height = max(80, min(400, line_count * 18 + 10))
                dpg.add_input_text(
                    default_value=json_text,
                    multiline=True,
                    readonly=True,
                    width=-1,
                    height=text_height,
                    tab_input=True,
                )
                dpg.add_spacer(height=4)
    
    def _display_message(self, message: str, execution_time: float):
        """Display a simple message in results."""
        container = "query_results_container"
        
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)
        
        if dpg.does_item_exist("query_result_info"):
            dpg.set_value("query_result_info", f"({execution_time:.1f}ms)")
        
        dpg.add_text(message, parent=container, color=(0, 237, 100, 255))
    
    def _display_error(self, error: str):
        """Display an error in results."""
        container = "query_results_container"
        
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)
        
        if dpg.does_item_exist("query_result_info"):
            dpg.set_value("query_result_info", "Error")
        
        dpg.add_text(f"Error: {error}", parent=container, color=(220, 60, 60, 255))
    
    def _display_explain(self, explain: dict):
        """Display explain plan results."""
        container = "query_results_container"
        
        if dpg.does_item_exist(container):
            dpg.delete_item(container, children_only=True)
        
        if dpg.does_item_exist("query_result_info"):
            dpg.set_value("query_result_info", "Explain Plan")
        
        # Extract key info
        query_planner = explain.get("queryPlanner", {})
        exec_stats = explain.get("executionStats", {})
        
        dpg.add_text("Query Plan", parent=container, color=(200, 200, 200, 255))
        dpg.add_separator(parent=container)
        
        winning_plan = query_planner.get("winningPlan", {})
        stage = winning_plan.get("stage", "Unknown")
        
        dpg.add_text(f"Winning Plan Stage: {stage}", parent=container)
        
        if "indexName" in winning_plan:
            dpg.add_text(f"Index Used: {winning_plan['indexName']}", parent=container, color=(0, 237, 100, 255))
        elif stage == "COLLSCAN":
            dpg.add_text("⚠ Collection Scan (no index used)", parent=container, color=(230, 180, 30, 255))
        
        dpg.add_spacer(parent=container, height=10)
        dpg.add_text("Execution Stats", parent=container, color=(200, 200, 200, 255))
        dpg.add_separator(parent=container)
        
        dpg.add_text(f"Documents Examined: {exec_stats.get('totalDocsExamined', 'N/A')}", parent=container)
        dpg.add_text(f"Documents Returned: {exec_stats.get('nReturned', 'N/A')}", parent=container)
        dpg.add_text(f"Execution Time: {exec_stats.get('executionTimeMillis', 'N/A')}ms", parent=container)
        
        dpg.add_spacer(parent=container, height=10)
        dpg.add_text("Full Explain Output", parent=container, color=(128, 128, 135, 255))
        
        with dpg.tree_node(label="Raw JSON", parent=container):
            dpg.add_input_text(
                default_value=doc_to_json(explain, indent=2),
                multiline=True,
                readonly=True,
                width=-1,
                height=200,
                tab_input=True
            )
    
    def _save_to_history(self, query_type: str, query: str, db: str, coll: str, affected: int, execution_time: float):
        """Save query to history."""
        store = get_config_store()
        
        item = QueryHistoryItem(
            connection_id=self.connection_id,
            database=db,
            collection=coll,
            query_type=query_type,
            query=query,
            execution_time_ms=execution_time,
            documents_affected=affected,
            timestamp=datetime.now()
        )
        
        store.add_query_history(item)
    
    def _show_history_popup(self):
        """Show query history popup."""
        if dpg.does_item_exist("history_popup"):
            dpg.delete_item("history_popup")
        
        store = get_config_store()
        history = store.get_query_history(self.connection_id, limit=20)
        
        with dpg.window(
            label="Query History",
            tag="history_popup",
            width=600,
            height=400,
            pos=[
                (dpg.get_viewport_width() - 600) // 2,
                (dpg.get_viewport_height() - 400) // 2
            ],
            no_resize=False,
            on_close=lambda: dpg.delete_item("history_popup")
        ):
            if not history:
                dpg.add_text("No query history", color=(128, 128, 135, 255))
                return
            
            with dpg.child_window(autosize_x=True, autosize_y=True, border=False):
                for item in history:
                    with dpg.group(horizontal=True):
                        # Type badge
                        type_colors = {
                            "find": (60, 145, 230, 255),
                            "aggregate": (156, 120, 200, 255),
                            "update": (230, 180, 30, 255),
                            "delete": (220, 60, 60, 255),
                        }
                        color = type_colors.get(item.query_type, (128, 128, 135, 255))
                        dpg.add_text(f"[{item.query_type.upper()}]", color=color)
                        
                        dpg.add_spacer(width=10)
                        
                        # Query preview
                        preview = item.query[:50] + "..." if len(item.query) > 50 else item.query
                        query_btn = dpg.add_selectable(
                            label=preview,
                            callback=lambda s, a, q: self._use_history_query(q),
                            user_data=item
                        )
                        
                        dpg.add_spacer(width=-1)
                        
                        # Time
                        dpg.add_text(
                            item.timestamp.strftime("%H:%M:%S"),
                            color=(128, 128, 135, 255)
                        )
                    
                    dpg.add_separator()
    
    def _use_history_query(self, item: QueryHistoryItem):
        """Use a query from history."""
        # Set context
        self.set_context(item.database, item.collection)
        
        # Set query based on type
        if item.query_type == "find":
            if dpg.does_item_exist("find_filter"):
                dpg.set_value("find_filter", item.query)
        elif item.query_type == "aggregate":
            if dpg.does_item_exist("aggregate_pipeline"):
                dpg.set_value("aggregate_pipeline", item.query)
        
        dpg.delete_item("history_popup")
        toast_info("Query loaded from history")
    
    def _show_saved_queries_popup(self):
        """Show saved queries popup."""
        toast_info("Saved queries coming soon")
    
    def execute_current(self):
        """Execute the current query (called by keyboard shortcut)."""
        # Get active tab and execute appropriate query
        # For now, default to find
        self._execute_find()
