"""Viewport menu bar for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional


class MenuBar:
    """Viewport-level menu bar."""
    
    def __init__(self, app):
        """
        Initialize menu bar.
        
        Args:
            app: Reference to the main application for callbacks
        """
        self.app = app
        self._menu_bar_id: Optional[int] = None
        self._menu_bar_id = None
    
    def create(self, parent):
        """Create the menu bar inside the given window."""
        with dpg.menu_bar(parent=parent) as self._menu_bar_id:
            # ==================== File Menu ====================
            with dpg.menu(label="File"):
                dpg.add_menu_item(
                    label="New Connection",
                    shortcut="Ctrl+N",
                    callback=lambda: self.app.on_new_connection()
                )
                dpg.add_menu_item(
                    label="New Query Tab",
                    shortcut="Ctrl+T",
                    callback=lambda: self.app.on_new_query_tab()
                )
                
                dpg.add_separator()
                
                dpg.add_menu_item(
                    label="Import Data...",
                    callback=lambda: self.app.on_import()
                )
                dpg.add_menu_item(
                    label="Export Data...",
                    callback=lambda: self.app.on_export()
                )
                
                dpg.add_separator()
                
                dpg.add_menu_item(
                    label="Disconnect",
                    callback=lambda: self.app.on_disconnect()
                )
                
                dpg.add_separator()
                
                dpg.add_menu_item(
                    label="Exit",
                    shortcut="Alt+F4",
                    callback=lambda: dpg.stop_dearpygui()
                )
            
            # ==================== View Menu ====================
            with dpg.menu(label="View"):
                dpg.add_menu_item(
                    label="Toggle Fullscreen",
                    shortcut="F11",
                    callback=lambda: dpg.toggle_viewport_fullscreen()
                )
                
                dpg.add_separator()
                
                dpg.add_menu_item(
                    label="Refresh",
                    shortcut="F5",
                    callback=lambda: self.app.on_refresh()
                )
                
                dpg.add_separator()
                
                dpg.add_menu_item(
                    label="Toggle Theme",
                    callback=lambda: self.app.on_toggle_theme()
                )
            
            # ==================== Tools Menu ====================
            with dpg.menu(label="Tools"):
                dpg.add_menu_item(
                    label="Manage Indexes",
                    callback=lambda: self.app.on_manage_indexes()
                )
                dpg.add_menu_item(
                    label="Analyze Schema",
                    callback=lambda: self.app.on_analyze_schema()
                )
                
                dpg.add_separator()
                
                dpg.add_menu_item(
                    label="Server Statistics",
                    callback=lambda: self.app.on_show_server_stats()
                )
            
            # ==================== Help Menu ====================
            with dpg.menu(label="Help"):
                dpg.add_menu_item(
                    label="Keyboard Shortcuts",
                    shortcut="F1",
                    callback=lambda: self.app.on_show_shortcuts()
                )
                
                dpg.add_separator()
                
                dpg.add_menu_item(
                    label="Debug Tools",
                    callback=lambda: dpg.show_tool(dpg.mvTool_Metrics)
                )
                
                dpg.add_separator()
                
                dpg.add_menu_item(
                    label="About MongoDB Explorer",
                    callback=lambda: self._show_about()
                )
    
    def _show_about(self):
        """Show about dialog."""
        tag = "about_dialog"
        
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        
        with dpg.window(
            label="About MongoDB Explorer",
            tag=tag,
            modal=True,
            width=400,
            height=220,
            pos=[
                (dpg.get_viewport_width() - 400) // 2,
                (dpg.get_viewport_height() - 220) // 2
            ],
            no_resize=True,
            on_close=lambda: dpg.delete_item(tag)
        ):
            dpg.add_text("MongoDB Explorer", color=(0, 237, 100, 255))
            dpg.add_text("Version 1.0.0")
            dpg.add_spacer(height=10)
            dpg.add_text("A powerful MongoDB client built with DearPyGui")
            dpg.add_spacer(height=10)
            dpg.add_text("Features:", color=(200, 200, 200, 255))
            dpg.add_text("• Connect to MongoDB clusters", color=(128, 128, 135, 255))
            dpg.add_text("• Browse databases and collections", color=(128, 128, 135, 255))
            dpg.add_text("• Query, insert, update, delete documents", color=(128, 128, 135, 255))
            dpg.add_text("• Manage indexes and analyze schemas", color=(128, 128, 135, 255))
            dpg.add_text("• Import/Export data", color=(128, 128, 135, 255))
            
            dpg.add_spacer(height=15)
            
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=-1)
                dpg.add_button(
                    label="Close",
                    width=80,
                    callback=lambda: dpg.delete_item(tag)
                )

