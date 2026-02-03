"""Import/Export functionality for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional, List, Dict, Any, Callable
import json
import os
from datetime import datetime
from pathlib import Path

from db.mongo_client import MongoClientWrapper
from ui.theme import get_theme_manager
from ui.toast import toast_success, toast_error, toast_info, toast_warning
from utils.threading_utils import get_task_executor
from utils.json_helpers import doc_to_json, json_to_doc, MongoJSONEncoder


class ImportExportManager:
    """Manager for importing and exporting data."""
    
    def __init__(self, client: MongoClientWrapper):
        """
        Initialize import/export manager.
        
        Args:
            client: MongoDB client wrapper
        """
        self.client = client
    
    def show_export_dialog(self, database: str, collection: str):
        """Show export dialog for a collection."""
        tag = "export_dialog"
        
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        
        # Default filename
        default_filename = f"{database}_{collection}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        default_path = str(Path.home() / default_filename)
        
        with dpg.window(
            label=f"Export - {database}.{collection}",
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
            dpg.add_text(f"Export collection {collection}")
            dpg.add_separator()
            dpg.add_spacer(height=10)
            
            # Format selection
            dpg.add_text("Export Format:")
            dpg.add_radio_button(
                tag="export_format",
                items=["JSON (Array)", "JSON Lines (NDJSON)", "CSV"],
                default_value="JSON (Array)",
                horizontal=True
            )
            
            dpg.add_spacer(height=10)
            
            # Output file
            dpg.add_text("Output File:")
            with dpg.group(horizontal=True):
                dpg.add_input_text(
                    tag="export_path",
                    default_value=default_path,
                    width=-50
                )
                dpg.add_button(
                    label="...",
                    width=40,
                    callback=lambda: self._show_file_selector("export_path", save=True, default=default_filename)
                )
            
            dpg.add_spacer(height=10)
            
            # Filter (optional)
            dpg.add_text("Filter (optional JSON):")
            dpg.add_input_text(
                tag="export_filter",
                hint='{ "field": "value" }',
                width=-1,
                multiline=True,
                height=60
            )
            
            dpg.add_spacer(height=10)
            
            # Options
            dpg.add_text("Options:")
            with dpg.group(horizontal=True):
                dpg.add_checkbox(label="Pretty Print", tag="export_pretty", default_value=True)
                dpg.add_spacer(width=20)
                dpg.add_text("Limit:")
                dpg.add_input_int(
                    tag="export_limit",
                    default_value=0,
                    width=100,
                    min_value=0
                )
                dpg.add_text("(0 = no limit)", color=(128, 128, 135, 255))
            
            dpg.add_spacer(height=10)
            
            # Progress
            dpg.add_text("", tag="export_status", color=(128, 128, 135, 255))
            dpg.add_progress_bar(tag="export_progress", default_value=0, width=-1, show=False)
            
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
                export_btn = dpg.add_button(
                    label="Export",
                    tag="export_btn",
                    width=80,
                    callback=lambda: self._do_export(database, collection)
                )
                dpg.bind_item_theme(export_btn, get_theme_manager().get_button_theme("primary"))
    
    def _do_export(self, database: str, collection: str):
        """Execute the export."""
        export_format = dpg.get_value("export_format")
        export_path = dpg.get_value("export_path").strip()
        filter_text = dpg.get_value("export_filter").strip()
        pretty = dpg.get_value("export_pretty")
        limit = dpg.get_value("export_limit")
        
        if not export_path:
            toast_error("Please specify output file path")
            return
        
        # Parse filter if provided
        filter_doc = None
        if filter_text:
            try:
                filter_doc = json_to_doc(filter_text)
            except Exception as e:
                toast_error(f"Invalid filter JSON: {str(e)}")
                return
        
        # Show progress
        dpg.configure_item("export_progress", show=True)
        dpg.configure_item("export_btn", enabled=False)
        dpg.set_value("export_status", "Counting documents...")
        
        def do_export():
            # Count total documents
            _, total = self.client.find_documents(
                database, collection,
                filter=filter_doc,
                limit=1
            )
            
            if limit > 0:
                total = min(total, limit)
            
            # Fetch all documents
            documents = []
            batch_size = 1000
            skip = 0
            
            while True:
                docs, _ = self.client.find_documents(
                    database, collection,
                    filter=filter_doc,
                    skip=skip,
                    limit=min(batch_size, (limit - len(documents)) if limit > 0 else batch_size)
                )
                
                if not docs:
                    break
                
                documents.extend(docs)
                skip += len(docs)
                
                # Update progress
                progress = len(documents) / total if total > 0 else 0
                dpg.set_value("export_progress", progress)
                dpg.set_value("export_status", f"Fetching documents... ({len(documents)}/{total})")
                
                if limit > 0 and len(documents) >= limit:
                    break
            
            # Write to file
            dpg.set_value("export_status", "Writing to file...")
            
            with open(export_path, "w", encoding="utf-8") as f:
                if export_format == "JSON (Array)":
                    indent = 2 if pretty else None
                    json.dump(documents, f, cls=MongoJSONEncoder, indent=indent, ensure_ascii=False)
                
                elif export_format == "JSON Lines (NDJSON)":
                    for doc in documents:
                        f.write(json.dumps(doc, cls=MongoJSONEncoder, ensure_ascii=False) + "\n")
                
                elif export_format == "CSV":
                    self._write_csv(f, documents)
            
            return len(documents)
        
        def on_success(count):
            dpg.configure_item("export_progress", show=False)
            dpg.configure_item("export_btn", enabled=True)
            dpg.set_value("export_status", f"Exported {count} documents")
            toast_success(f"Exported {count} documents to {export_path}")
        
        def on_error(error):
            dpg.configure_item("export_progress", show=False)
            dpg.configure_item("export_btn", enabled=True)
            dpg.set_value("export_status", f"Error: {str(error)}")
            toast_error(f"Export failed: {str(error)}")
        
        get_task_executor().submit(do_export, on_success=on_success, on_error=on_error)
    
    def _write_csv(self, file, documents: List[Dict]):
        """Write documents to CSV format."""
        if not documents:
            return
        
        import csv
        
        # Collect all field names
        all_fields = set()
        for doc in documents:
            all_fields.update(self._flatten_keys(doc))
        
        fields = sorted(all_fields)
        
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        
        for doc in documents:
            flat = self._flatten_dict(doc)
            writer.writerow({k: str(v) if v is not None else "" for k, v in flat.items()})
    
    def _flatten_keys(self, d: dict, parent_key: str = "") -> set:
        """Get all keys from a nested dict."""
        keys = set()
        for k, v in d.items():
            new_key = f"{parent_key}.{k}" if parent_key else k
            if isinstance(v, dict):
                keys.update(self._flatten_keys(v, new_key))
            else:
                keys.add(new_key)
        return keys
    
    def _flatten_dict(self, d: dict, parent_key: str = "") -> dict:
        """Flatten a nested dict."""
        items = {}
        for k, v in d.items():
            new_key = f"{parent_key}.{k}" if parent_key else k
            if isinstance(v, dict):
                items.update(self._flatten_dict(v, new_key))
            else:
                items[new_key] = v
        return items
    
    def show_import_dialog(self, database: str, collection: str):
        """Show import dialog for a collection."""
        tag = "import_dialog"
        
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        
        with dpg.window(
            label=f"Import - {database}.{collection}",
            tag=tag,
            modal=True,
            width=500,
            height=380,
            pos=[
                (dpg.get_viewport_width() - 500) // 2,
                (dpg.get_viewport_height() - 380) // 2
            ],
            no_resize=True,
            on_close=lambda: dpg.delete_item(tag)
        ):
            dpg.add_text(f"Import into collection {collection}")
            dpg.add_separator()
            dpg.add_spacer(height=10)
            
            # Format selection
            dpg.add_text("Import Format:")
            dpg.add_radio_button(
                tag="import_format",
                items=["JSON (Array)", "JSON Lines (NDJSON)", "CSV"],
                default_value="JSON (Array)",
                horizontal=True
            )
            
            dpg.add_spacer(height=10)
            
            # Input file
            dpg.add_text("Input File:")
            with dpg.group(horizontal=True):
                dpg.add_input_text(
                    tag="import_path",
                    width=-50
                )
                dpg.add_button(
                    label="...",
                    width=40,
                    callback=lambda: self._show_file_selector("import_path", save=False)
                )
            
            dpg.add_spacer(height=10)
            
            # Options
            dpg.add_text("Options:")
            with dpg.group(horizontal=True):
                dpg.add_checkbox(label="Stop on error", tag="import_stop_on_error", default_value=False)
                dpg.add_spacer(width=20)
                dpg.add_checkbox(label="Skip duplicates", tag="import_skip_duplicates", default_value=True)
            
            dpg.add_spacer(height=10)
            
            # CSV options
            with dpg.collapsing_header(label="CSV Options", tag="csv_options"):
                with dpg.group(horizontal=True):
                    dpg.add_text("Delimiter:")
                    dpg.add_input_text(tag="csv_delimiter", default_value=",", width=30)
                    dpg.add_spacer(width=20)
                    dpg.add_checkbox(label="First row is header", tag="csv_header", default_value=True)
            
            dpg.add_spacer(height=10)
            
            # Progress
            dpg.add_text("", tag="import_status", color=(128, 128, 135, 255))
            dpg.add_progress_bar(tag="import_progress", default_value=0, width=-1, show=False)
            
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
                import_btn = dpg.add_button(
                    label="Import",
                    tag="import_btn",
                    width=80,
                    callback=lambda: self._do_import(database, collection)
                )
                dpg.bind_item_theme(import_btn, get_theme_manager().get_button_theme("primary"))
    
    def _do_import(self, database: str, collection: str):
        """Execute the import."""
        import_format = dpg.get_value("import_format")
        import_path = dpg.get_value("import_path").strip()
        stop_on_error = dpg.get_value("import_stop_on_error")
        skip_duplicates = dpg.get_value("import_skip_duplicates")
        
        if not import_path:
            toast_error("Please specify input file path")
            return
        
        if not os.path.exists(import_path):
            toast_error("File not found")
            return
        
        # Show progress
        dpg.configure_item("import_progress", show=True)
        dpg.configure_item("import_btn", enabled=False)
        dpg.set_value("import_status", "Reading file...")
        
        def do_import():
            # Read file
            with open(import_path, "r", encoding="utf-8") as f:
                if import_format == "JSON (Array)":
                    documents = json.load(f)
                    if not isinstance(documents, list):
                        documents = [documents]
                
                elif import_format == "JSON Lines (NDJSON)":
                    documents = []
                    for line in f:
                        line = line.strip()
                        if line:
                            documents.append(json.loads(line))
                
                elif import_format == "CSV":
                    documents = self._read_csv(f)
            
            # Convert JSON types
            documents = [json_to_doc(doc) if isinstance(doc, str) else doc for doc in documents]
            
            total = len(documents)
            inserted = 0
            errors = 0
            
            # Insert in batches
            batch_size = 1000
            for i in range(0, total, batch_size):
                batch = documents[i:i + batch_size]
                
                try:
                    result = self.client.insert_documents(database, collection, batch, ordered=stop_on_error)
                    inserted += len(result)
                except Exception as e:
                    if stop_on_error:
                        raise
                    errors += len(batch)
                
                # Update progress
                progress = (i + len(batch)) / total
                dpg.set_value("import_progress", progress)
                dpg.set_value("import_status", f"Importing... ({i + len(batch)}/{total})")
            
            return inserted, errors
        
        def on_success(result):
            inserted, errors = result
            dpg.configure_item("import_progress", show=False)
            dpg.configure_item("import_btn", enabled=True)
            dpg.set_value("import_status", f"Imported {inserted} documents ({errors} errors)")
            if errors > 0:
                toast_warning(f"Imported {inserted} documents with {errors} errors")
            else:
                toast_success(f"Imported {inserted} documents")
        
        def on_error(error):
            dpg.configure_item("import_progress", show=False)
            dpg.configure_item("import_btn", enabled=True)
            dpg.set_value("import_status", f"Error: {str(error)}")
            toast_error(f"Import failed: {str(error)}")
        
        get_task_executor().submit(do_import, on_success=on_success, on_error=on_error)
    
    def _read_csv(self, file) -> List[Dict]:
        """Read CSV file into documents."""
        import csv
        
        delimiter = dpg.get_value("csv_delimiter") or ","
        has_header = dpg.get_value("csv_header")
        
        reader = csv.reader(file, delimiter=delimiter)
        
        if has_header:
            headers = next(reader)
        else:
            # Use col0, col1, etc.
            first_row = next(reader)
            headers = [f"col{i}" for i in range(len(first_row))]
            # Put first row back
            file.seek(0)
            next(reader)  # Skip again if needed
        
        documents = []
        for row in reader:
            doc = {}
            for i, value in enumerate(row):
                if i < len(headers):
                    # Try to convert types
                    try:
                        value = int(value)
                    except ValueError:
                        try:
                            value = float(value)
                        except ValueError:
                            pass
                    doc[headers[i]] = value
            documents.append(doc)
        
        return documents
    
    def _show_file_selector(self, target_input: str, save: bool = False, default: str = ""):
        """Show a simple file path input dialog."""
        # DearPyGui doesn't have native file dialogs, so we use an input dialog
        # In a real app, you'd use tkinter or native dialogs
        
        tag = "file_selector_dialog"
        
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        
        current_value = dpg.get_value(target_input) if dpg.does_item_exist(target_input) else ""
        
        with dpg.window(
            label="Select File",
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
            dpg.add_text("Enter file path:")
            dpg.add_input_text(
                tag="file_selector_input",
                default_value=current_value or default or str(Path.home()),
                width=-1
            )
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Cancel",
                    width=80,
                    callback=lambda: dpg.delete_item(tag)
                )
                dpg.add_spacer(width=10)
                
                def apply_selection():
                    value = dpg.get_value("file_selector_input")
                    if dpg.does_item_exist(target_input):
                        dpg.set_value(target_input, value)
                    dpg.delete_item(tag)
                
                ok_btn = dpg.add_button(
                    label="OK",
                    width=80,
                    callback=apply_selection
                )
                dpg.bind_item_theme(ok_btn, get_theme_manager().get_button_theme("primary"))
