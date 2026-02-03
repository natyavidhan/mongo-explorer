"""Premium theming system for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional
from db.config_store import get_config_store


# MongoDB brand colors
MONGODB_GREEN = (0, 237, 100)
MONGODB_GREEN_DARK = (0, 180, 75)
MONGODB_GREEN_LIGHT = (50, 255, 130)

# Syntax highlighting colors
SYNTAX_COLORS = {
    "string": (206, 145, 120, 255),      # Orange-ish for strings
    "number": (181, 206, 168, 255),      # Light green for numbers
    "boolean": (86, 156, 214, 255),      # Blue for booleans
    "null": (128, 128, 135, 255),        # Gray for null
    "key": (156, 220, 254, 255),         # Light blue for keys
    "objectid": (78, 201, 176, 255),     # Teal for ObjectId
    "date": (220, 220, 170, 255),        # Yellow-ish for dates
    "binary": (200, 120, 200, 255),      # Purple for binary
    "regex": (215, 186, 125, 255),       # Gold for regex
}

# Theme color palettes
DARK_THEME = {
    "name": "dark",
    
    # Backgrounds
    "window_bg": (25, 25, 28, 255),
    "child_bg": (30, 30, 35, 255),
    "popup_bg": (35, 35, 40, 255),
    "menu_bar_bg": (20, 20, 23, 255),
    
    # Frame backgrounds (inputs, buttons, etc.)
    "frame_bg": (42, 42, 48, 255),
    "frame_bg_hovered": (55, 55, 62, 255),
    "frame_bg_active": (65, 65, 75, 255),
    
    # Buttons
    "button": (55, 55, 62, 255),
    "button_hovered": (70, 70, 80, 255),
    "button_active": (80, 80, 92, 255),
    
    # Primary accent (MongoDB green)
    "accent": (*MONGODB_GREEN, 255),
    "accent_hovered": (*MONGODB_GREEN_LIGHT, 255),
    "accent_active": (*MONGODB_GREEN_DARK, 255),
    
    # Headers (collapsible, tree nodes)
    "header": (45, 45, 52, 255),
    "header_hovered": (60, 60, 70, 255),
    "header_active": (70, 70, 82, 255),
    
    # Tabs
    "tab": (35, 35, 40, 255),
    "tab_hovered": (50, 50, 58, 255),
    "tab_active": (45, 45, 52, 255),
    "tab_unfocused": (30, 30, 35, 255),
    "tab_unfocused_active": (40, 40, 45, 255),
    
    # Tables
    "table_header_bg": (38, 38, 45, 255),
    "table_row_bg": (30, 30, 35, 255),
    "table_row_bg_alt": (35, 35, 40, 255),
    "table_border_strong": (55, 55, 65, 255),
    "table_border_light": (45, 45, 52, 255),
    
    # Scrollbar
    "scrollbar_bg": (25, 25, 28, 255),
    "scrollbar_grab": (60, 60, 70, 255),
    "scrollbar_grab_hovered": (80, 80, 92, 255),
    "scrollbar_grab_active": (100, 100, 115, 255),
    
    # Separator / Border
    "separator": (55, 55, 65, 255),
    "border": (55, 55, 65, 255),
    "border_shadow": (0, 0, 0, 0),
    
    # Text
    "text": (230, 230, 235, 255),
    "text_disabled": (128, 128, 135, 255),
    "text_selected_bg": (0, 150, 80, 100),
    
    # Selections
    "check_mark": (*MONGODB_GREEN, 255),
    "slider_grab": (*MONGODB_GREEN, 255),
    "slider_grab_active": (*MONGODB_GREEN_LIGHT, 255),
    
    # Resize grip
    "resize_grip": (50, 50, 58, 100),
    "resize_grip_hovered": (*MONGODB_GREEN, 180),
    "resize_grip_active": (*MONGODB_GREEN, 255),
    
    # Title bar
    "title_bg": (20, 20, 23, 255),
    "title_bg_active": (25, 25, 28, 255),
    "title_bg_collapsed": (20, 20, 23, 255),
    
    # Docking
    "docking_empty_bg": (20, 20, 23, 255),
    "docking_preview": (*MONGODB_GREEN, 180),
    
    # Plots
    "plot_bg": (30, 30, 35, 255),
    "plot_border": (55, 55, 65, 255),
    "plot_lines": (*MONGODB_GREEN, 255),
    
    # Nav highlight
    "nav_highlight": (*MONGODB_GREEN, 255),
    "nav_windowing_highlight": (255, 255, 255, 180),
    "nav_windowing_dim_bg": (0, 0, 0, 50),
    
    # Modal dim
    "modal_window_dim_bg": (0, 0, 0, 150),
}

LIGHT_THEME = {
    "name": "light",
    
    # Backgrounds
    "window_bg": (248, 248, 252, 255),
    "child_bg": (255, 255, 255, 255),
    "popup_bg": (255, 255, 255, 255),
    "menu_bar_bg": (240, 240, 245, 255),
    
    # Frame backgrounds
    "frame_bg": (235, 235, 242, 255),
    "frame_bg_hovered": (225, 225, 232, 255),
    "frame_bg_active": (215, 215, 225, 255),
    
    # Buttons
    "button": (230, 230, 238, 255),
    "button_hovered": (220, 220, 228, 255),
    "button_active": (210, 210, 220, 255),
    
    # Primary accent
    "accent": (0, 200, 85, 255),
    "accent_hovered": (0, 220, 95, 255),
    "accent_active": (0, 180, 75, 255),
    
    # Headers
    "header": (235, 235, 242, 255),
    "header_hovered": (225, 225, 232, 255),
    "header_active": (215, 215, 225, 255),
    
    # Tabs
    "tab": (230, 230, 238, 255),
    "tab_hovered": (220, 220, 228, 255),
    "tab_active": (255, 255, 255, 255),
    "tab_unfocused": (235, 235, 242, 255),
    "tab_unfocused_active": (245, 245, 250, 255),
    
    # Tables
    "table_header_bg": (235, 235, 242, 255),
    "table_row_bg": (255, 255, 255, 255),
    "table_row_bg_alt": (248, 248, 252, 255),
    "table_border_strong": (200, 200, 210, 255),
    "table_border_light": (220, 220, 228, 255),
    
    # Scrollbar
    "scrollbar_bg": (240, 240, 245, 255),
    "scrollbar_grab": (200, 200, 210, 255),
    "scrollbar_grab_hovered": (180, 180, 190, 255),
    "scrollbar_grab_active": (160, 160, 175, 255),
    
    # Separator / Border
    "separator": (200, 200, 210, 255),
    "border": (200, 200, 210, 255),
    "border_shadow": (0, 0, 0, 0),
    
    # Text
    "text": (30, 30, 35, 255),
    "text_disabled": (140, 140, 150, 255),
    "text_selected_bg": (0, 200, 85, 80),
    
    # Selections
    "check_mark": (0, 200, 85, 255),
    "slider_grab": (0, 200, 85, 255),
    "slider_grab_active": (0, 220, 95, 255),
    
    # Resize grip
    "resize_grip": (200, 200, 210, 100),
    "resize_grip_hovered": (0, 200, 85, 180),
    "resize_grip_active": (0, 200, 85, 255),
    
    # Title bar
    "title_bg": (240, 240, 245, 255),
    "title_bg_active": (235, 235, 242, 255),
    "title_bg_collapsed": (240, 240, 245, 255),
    
    # Docking
    "docking_empty_bg": (248, 248, 252, 255),
    "docking_preview": (0, 200, 85, 180),
    
    # Plots
    "plot_bg": (255, 255, 255, 255),
    "plot_border": (200, 200, 210, 255),
    "plot_lines": (0, 200, 85, 255),
    
    # Nav highlight
    "nav_highlight": (0, 200, 85, 255),
    "nav_windowing_highlight": (0, 0, 0, 180),
    "nav_windowing_dim_bg": (255, 255, 255, 50),
    
    # Modal dim
    "modal_window_dim_bg": (0, 0, 0, 100),
}

# State colors
SUCCESS_COLOR = (0, 200, 85, 255)
ERROR_COLOR = (220, 60, 60, 255)
WARNING_COLOR = (230, 180, 30, 255)
INFO_COLOR = (60, 145, 230, 255)

# Syntax highlighting colors (for JSON)
SYNTAX_COLORS = {
    "string": (206, 145, 120, 255),
    "number": (181, 206, 168, 255),
    "boolean": (86, 156, 214, 255),
    "null": (128, 128, 135, 255),
    "key": (156, 220, 254, 255),
    "bracket": (220, 220, 170, 255),
    "operator": (200, 200, 200, 255),
}


class ThemeManager:
    """Manages application theming."""
    
    def __init__(self):
        self._current_theme_name = "dark"
        self._themes: dict[str, int] = {}
        self._current_theme: Optional[int] = None
        self._button_themes: dict[str, int] = {}
        self._font_registry: Optional[int] = None
        self._default_font: Optional[int] = None
        self._mono_font: Optional[int] = None
        self._heading_font: Optional[int] = None
    
    def initialize(self):
        """Initialize all themes and fonts."""
        self._create_themes()
        self._create_fonts()
        self._create_button_themes()
        
        # Load saved preference
        store = get_config_store()
        saved_theme = store.get_preference("theme", "dark")
        self.apply_theme(saved_theme)
    
    def _create_themes(self):
        """Create the dark and light themes."""
        self._themes["dark"] = self._create_theme_from_palette(DARK_THEME)
        self._themes["light"] = self._create_theme_from_palette(LIGHT_THEME)
    
    def _create_theme_from_palette(self, palette: dict) -> int:
        """Create a DearPyGui theme from a color palette."""
        with dpg.theme() as theme:
            with dpg.theme_component(dpg.mvAll):
                # Background colors
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, palette["window_bg"])
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, palette["child_bg"])
                dpg.add_theme_color(dpg.mvThemeCol_PopupBg, palette["popup_bg"])
                dpg.add_theme_color(dpg.mvThemeCol_MenuBarBg, palette["menu_bar_bg"])
                
                # Frame backgrounds
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, palette["frame_bg"])
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, palette["frame_bg_hovered"])
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgActive, palette["frame_bg_active"])
                
                # Buttons
                dpg.add_theme_color(dpg.mvThemeCol_Button, palette["button"])
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, palette["button_hovered"])
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, palette["button_active"])
                
                # Headers
                dpg.add_theme_color(dpg.mvThemeCol_Header, palette["header"])
                dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, palette["header_hovered"])
                dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, palette["header_active"])
                
                # Tabs
                dpg.add_theme_color(dpg.mvThemeCol_Tab, palette["tab"])
                dpg.add_theme_color(dpg.mvThemeCol_TabHovered, palette["tab_hovered"])
                dpg.add_theme_color(dpg.mvThemeCol_TabActive, palette["tab_active"])
                dpg.add_theme_color(dpg.mvThemeCol_TabUnfocused, palette["tab_unfocused"])
                dpg.add_theme_color(dpg.mvThemeCol_TabUnfocusedActive, palette["tab_unfocused_active"])
                
                # Tables
                dpg.add_theme_color(dpg.mvThemeCol_TableHeaderBg, palette["table_header_bg"])
                dpg.add_theme_color(dpg.mvThemeCol_TableRowBg, palette["table_row_bg"])
                dpg.add_theme_color(dpg.mvThemeCol_TableRowBgAlt, palette["table_row_bg_alt"])
                dpg.add_theme_color(dpg.mvThemeCol_TableBorderStrong, palette["table_border_strong"])
                dpg.add_theme_color(dpg.mvThemeCol_TableBorderLight, palette["table_border_light"])
                
                # Scrollbar
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarBg, palette["scrollbar_bg"])
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrab, palette["scrollbar_grab"])
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabHovered, palette["scrollbar_grab_hovered"])
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabActive, palette["scrollbar_grab_active"])
                
                # Separator / Border
                dpg.add_theme_color(dpg.mvThemeCol_Separator, palette["separator"])
                dpg.add_theme_color(dpg.mvThemeCol_Border, palette["border"])
                dpg.add_theme_color(dpg.mvThemeCol_BorderShadow, palette["border_shadow"])
                
                # Text
                dpg.add_theme_color(dpg.mvThemeCol_Text, palette["text"])
                dpg.add_theme_color(dpg.mvThemeCol_TextDisabled, palette["text_disabled"])
                dpg.add_theme_color(dpg.mvThemeCol_TextSelectedBg, palette["text_selected_bg"])
                
                # Selections
                dpg.add_theme_color(dpg.mvThemeCol_CheckMark, palette["check_mark"])
                dpg.add_theme_color(dpg.mvThemeCol_SliderGrab, palette["slider_grab"])
                dpg.add_theme_color(dpg.mvThemeCol_SliderGrabActive, palette["slider_grab_active"])
                
                # Resize grip
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGrip, palette["resize_grip"])
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripHovered, palette["resize_grip_hovered"])
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripActive, palette["resize_grip_active"])
                
                # Title bar
                dpg.add_theme_color(dpg.mvThemeCol_TitleBg, palette["title_bg"])
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, palette["title_bg_active"])
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgCollapsed, palette["title_bg_collapsed"])
                
                # Docking
                dpg.add_theme_color(dpg.mvThemeCol_DockingEmptyBg, palette["docking_empty_bg"])
                dpg.add_theme_color(dpg.mvThemeCol_DockingPreview, palette["docking_preview"])
                
                # Nav
                dpg.add_theme_color(dpg.mvThemeCol_NavHighlight, palette["nav_highlight"])
                dpg.add_theme_color(dpg.mvThemeCol_NavWindowingHighlight, palette["nav_windowing_highlight"])
                dpg.add_theme_color(dpg.mvThemeCol_NavWindowingDimBg, palette["nav_windowing_dim_bg"])
                
                # Modal dim
                dpg.add_theme_color(dpg.mvThemeCol_ModalWindowDimBg, palette["modal_window_dim_bg"])
                
                # Styles
                dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 4)
                dpg.add_theme_style(dpg.mvStyleVar_WindowRounding, 6)
                dpg.add_theme_style(dpg.mvStyleVar_ChildRounding, 4)
                dpg.add_theme_style(dpg.mvStyleVar_PopupRounding, 4)
                dpg.add_theme_style(dpg.mvStyleVar_ScrollbarRounding, 4)
                dpg.add_theme_style(dpg.mvStyleVar_GrabRounding, 4)
                dpg.add_theme_style(dpg.mvStyleVar_TabRounding, 4)
                
                dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 8, 5)
                dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 8, 5)
                dpg.add_theme_style(dpg.mvStyleVar_ItemInnerSpacing, 6, 4)
                dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 10, 10)
                dpg.add_theme_style(dpg.mvStyleVar_CellPadding, 6, 4)
                
                dpg.add_theme_style(dpg.mvStyleVar_ScrollbarSize, 14)
                dpg.add_theme_style(dpg.mvStyleVar_GrabMinSize, 12)
                dpg.add_theme_style(dpg.mvStyleVar_IndentSpacing, 20)
        
        return theme
    
    def _create_fonts(self):
        """Create font registry with fonts."""
        # DearPyGui uses the default font if no custom fonts are loaded
        # For now, we'll use the built-in font with scaling
        pass
    
    def _create_button_themes(self):
        """Create themed buttons for different states."""
        # Primary button (green)
        with dpg.theme() as primary_theme:
            with dpg.theme_component(dpg.mvButton):
                dpg.add_theme_color(dpg.mvThemeCol_Button, (*MONGODB_GREEN, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (*MONGODB_GREEN_LIGHT, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (*MONGODB_GREEN_DARK, 255))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (255, 255, 255, 255))
        self._button_themes["primary"] = primary_theme
        
        # Success button
        with dpg.theme() as success_theme:
            with dpg.theme_component(dpg.mvButton):
                dpg.add_theme_color(dpg.mvThemeCol_Button, SUCCESS_COLOR)
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (0, 220, 95, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (0, 180, 75, 255))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (255, 255, 255, 255))
        self._button_themes["success"] = success_theme
        
        # Danger button (red)
        with dpg.theme() as danger_theme:
            with dpg.theme_component(dpg.mvButton):
                dpg.add_theme_color(dpg.mvThemeCol_Button, ERROR_COLOR)
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (240, 80, 80, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (200, 50, 50, 255))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (255, 255, 255, 255))
        self._button_themes["danger"] = danger_theme
        
        # Warning button (yellow)
        with dpg.theme() as warning_theme:
            with dpg.theme_component(dpg.mvButton):
                dpg.add_theme_color(dpg.mvThemeCol_Button, WARNING_COLOR)
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (245, 195, 45, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (210, 165, 20, 255))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (30, 30, 35, 255))
        self._button_themes["warning"] = warning_theme
        
        # Info button (blue)
        with dpg.theme() as info_theme:
            with dpg.theme_component(dpg.mvButton):
                dpg.add_theme_color(dpg.mvThemeCol_Button, INFO_COLOR)
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (80, 165, 245, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (45, 125, 210, 255))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (255, 255, 255, 255))
        self._button_themes["info"] = info_theme
        
        # Ghost button (transparent)
        with dpg.theme() as ghost_theme:
            with dpg.theme_component(dpg.mvButton):
                dpg.add_theme_color(dpg.mvThemeCol_Button, (0, 0, 0, 0))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (255, 255, 255, 20))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (255, 255, 255, 40))
        self._button_themes["ghost"] = ghost_theme
    
    def apply_theme(self, theme_name: str):
        """Apply a theme by name."""
        if theme_name not in self._themes:
            theme_name = "dark"
        
        self._current_theme_name = theme_name
        self._current_theme = self._themes[theme_name]
        dpg.bind_theme(self._current_theme)
        
        # Save preference
        store = get_config_store()
        store.set_preference("theme", theme_name)
    
    def apply_dark_theme(self):
        """Apply the dark theme."""
        self.apply_theme("dark")
    
    def apply_light_theme(self):
        """Apply the light theme."""
        self.apply_theme("light")
    
    def toggle_theme(self):
        """Toggle between dark and light themes."""
        new_theme = "light" if self._current_theme_name == "dark" else "dark"
        self.apply_theme(new_theme)
    
    def get_current_theme_name(self) -> str:
        """Get the current theme name."""
        return self._current_theme_name
    
    def get_button_theme(self, style: str) -> int:
        """Get a button theme by style name."""
        return self._button_themes.get(style, self._button_themes.get("primary"))
    
    def get_palette(self) -> dict:
        """Get the current color palette."""
        return DARK_THEME if self._current_theme_name == "dark" else LIGHT_THEME
    
    def create_connection_theme(self, color: tuple[int, int, int]) -> int:
        """Create a theme with custom accent color for a connection window."""
        with dpg.theme() as theme:
            with dpg.theme_component(dpg.mvAll):
                # Use connection color as accent
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, (*color, 255))
                dpg.add_theme_color(dpg.mvThemeCol_CheckMark, (*color, 255))
                dpg.add_theme_color(dpg.mvThemeCol_SliderGrab, (*color, 255))
        return theme


# Global theme manager instance
_theme_manager: Optional[ThemeManager] = None


def get_theme_manager() -> ThemeManager:
    """Get the global theme manager instance."""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager()
    return _theme_manager
