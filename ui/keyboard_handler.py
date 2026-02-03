"""Global keyboard shortcuts handler for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional


class KeyboardHandler:
    """Manages global keyboard shortcuts."""
    
    def __init__(self, app):
        """
        Initialize keyboard handler.
        
        Args:
            app: Reference to the main application for callbacks
        """
        self.app = app
        self._handler_registry: Optional[int] = None
        self._ctrl_pressed = False
        self._shift_pressed = False
        self._alt_pressed = False
        self._setup()
    
    def _setup(self):
        """Setup global keyboard handlers."""
        with dpg.handler_registry() as self._handler_registry:
            # Modifier key tracking
            dpg.add_key_down_handler(dpg.mvKey_LControl, callback=self._on_ctrl_down)
            dpg.add_key_down_handler(dpg.mvKey_RControl, callback=self._on_ctrl_down)
            dpg.add_key_release_handler(dpg.mvKey_LControl, callback=self._on_ctrl_up)
            dpg.add_key_release_handler(dpg.mvKey_RControl, callback=self._on_ctrl_up)
            
            dpg.add_key_down_handler(dpg.mvKey_LShift, callback=self._on_shift_down)
            dpg.add_key_down_handler(dpg.mvKey_RShift, callback=self._on_shift_down)
            dpg.add_key_release_handler(dpg.mvKey_LShift, callback=self._on_shift_up)
            dpg.add_key_release_handler(dpg.mvKey_RShift, callback=self._on_shift_up)
            
            dpg.add_key_down_handler(dpg.mvKey_LAlt, callback=self._on_alt_down)
            dpg.add_key_down_handler(dpg.mvKey_RAlt, callback=self._on_alt_down)
            dpg.add_key_release_handler(dpg.mvKey_LAlt, callback=self._on_alt_up)
            dpg.add_key_release_handler(dpg.mvKey_RAlt, callback=self._on_alt_up)
            
            # Global key press handler
            dpg.add_key_press_handler(callback=self._on_key_press)
    
    def _on_ctrl_down(self, sender, app_data):
        self._ctrl_pressed = True
    
    def _on_ctrl_up(self, sender, app_data):
        self._ctrl_pressed = False
    
    def _on_shift_down(self, sender, app_data):
        self._shift_pressed = True
    
    def _on_shift_up(self, sender, app_data):
        self._shift_pressed = False
    
    def _on_alt_down(self, sender, app_data):
        self._alt_pressed = True
    
    def _on_alt_up(self, sender, app_data):
        self._alt_pressed = False
    
    def update(self):
        """Update keyboard state (call in main loop)."""
        # Poll keys to ensure state is correct
        self._ctrl_pressed = dpg.is_key_down(dpg.mvKey_LControl) or dpg.is_key_down(dpg.mvKey_RControl)
        self._shift_pressed = dpg.is_key_down(dpg.mvKey_LShift) or dpg.is_key_down(dpg.mvKey_RShift)
        self._alt_pressed = dpg.is_key_down(dpg.mvKey_LAlt) or dpg.is_key_down(dpg.mvKey_RAlt)
    
    def _on_key_press(self, sender, app_data):
        """Handle key press events."""
        key = app_data
        
        # Function keys (no modifiers needed)
        if key == dpg.mvKey_F1:
            self.app.on_show_shortcuts()
        elif key == dpg.mvKey_F5:
            self.app.on_refresh()
        elif key == dpg.mvKey_F11:
            dpg.toggle_viewport_fullscreen()
        
        # Ctrl + Key combinations
        elif self._ctrl_pressed and not self._shift_pressed and not self._alt_pressed:
            if key == dpg.mvKey_N:
                self.app.on_new_connection()
            elif key == dpg.mvKey_T:
                self.app.on_new_query_tab()
            elif key == dpg.mvKey_Return:
                self.app.on_execute_query()
        
        # Alt + Key combinations
        elif self._alt_pressed and not self._ctrl_pressed and not self._shift_pressed:
            if key == dpg.mvKey_F4:
                dpg.stop_dearpygui()
    
    def show_shortcuts_dialog(self):
        """Show the shortcuts dialog."""
        ShortcutsDialog.show()


class ShortcutsDialog:
    """Dialog showing all keyboard shortcuts."""
    
    SHORTCUTS = [
        ("General", [
            ("Ctrl+N", "New Connection"),
            ("Ctrl+T", "New Query Tab"),
            ("Ctrl+W", "Close Current Tab"),
            ("Ctrl+S", "Save"),
            ("Ctrl+,", "Settings"),
            ("F11", "Toggle Fullscreen"),
            ("Escape", "Close Modal / Cancel"),
        ]),
        ("Navigation", [
            ("Alt+1", "Focus Connections Panel"),
            ("Alt+2", "Focus Documents Panel"),
            ("Alt+3", "Focus Properties Panel"),
            ("F5", "Refresh Current View"),
        ]),
        ("Editing", [
            ("Ctrl+Z", "Undo"),
            ("Ctrl+Y", "Redo"),
            ("Ctrl+X", "Cut"),
            ("Ctrl+C", "Copy"),
            ("Ctrl+V", "Paste"),
            ("Ctrl+F", "Find"),
            ("Ctrl+Shift+F", "Find in Collection"),
        ]),
        ("Query", [
            ("Ctrl+Enter", "Execute Query"),
            ("Ctrl+Shift+E", "Explain Query"),
            ("Ctrl+Shift+S", "Save Query"),
            ("F2", "Open Query Console"),
            ("F3", "Open Aggregation Builder"),
        ]),
        ("Documents", [
            ("Ctrl+Shift+N", "New Document"),
            ("Delete", "Delete Selected"),
        ]),
        ("Zoom", [
            ("Ctrl++", "Zoom In"),
            ("Ctrl+-", "Zoom Out"),
            ("Ctrl+0", "Reset Zoom"),
        ]),
        ("Help", [
            ("F1", "Documentation"),
        ]),
    ]
    
    @staticmethod
    def show():
        """Show the shortcuts dialog."""
        if dpg.does_item_exist("shortcuts_dialog"):
            dpg.delete_item("shortcuts_dialog")
        
        with dpg.window(
            label="Keyboard Shortcuts",
            tag="shortcuts_dialog",
            modal=True,
            width=500,
            height=600,
            pos=[
                (dpg.get_viewport_width() - 500) // 2,
                (dpg.get_viewport_height() - 600) // 2
            ],
            no_resize=True,
            on_close=lambda: dpg.delete_item("shortcuts_dialog")
        ):
            with dpg.child_window(autosize_x=True, autosize_y=True, border=False):
                for category, shortcuts in ShortcutsDialog.SHORTCUTS:
                    with dpg.collapsing_header(label=category, default_open=True):
                        with dpg.table(
                            header_row=False,
                            borders_innerV=False,
                            borders_outerV=False,
                            borders_innerH=True,
                            borders_outerH=False
                        ):
                            dpg.add_table_column(width_fixed=True, init_width_or_weight=120)
                            dpg.add_table_column()
                            
                            for shortcut, description in shortcuts:
                                with dpg.table_row():
                                    dpg.add_text(shortcut, color=(0, 237, 100, 255))
                                    dpg.add_text(description)
                    
                    dpg.add_spacer(height=5)
