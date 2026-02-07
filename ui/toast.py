"""Toast notification system for MongoDB Explorer."""
import dearpygui.dearpygui as dpg
from typing import Optional
from enum import Enum
from dataclasses import dataclass
from collections import deque
import time


class ToastType(Enum):
    SUCCESS = "success"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class Toast:
    """A toast notification."""
    id: int
    message: str
    toast_type: ToastType
    duration: float
    created_at: float
    window_id: Optional[int] = None


class ToastManager:
    """Manages toast notifications."""
    
    # Colors for different toast types
    COLORS = {
        ToastType.SUCCESS: {
            "bg": (0, 180, 75, 240),
            "border": (0, 237, 100, 255),
            "text": (255, 255, 255, 255),
            "icon": "✓"
        },
        ToastType.ERROR: {
            "bg": (180, 50, 50, 240),
            "border": (220, 60, 60, 255),
            "text": (255, 255, 255, 255),
            "icon": "✕"
        },
        ToastType.WARNING: {
            "bg": (180, 140, 20, 240),
            "border": (230, 180, 30, 255),
            "text": (30, 30, 35, 255),
            "icon": "⚠"
        },
        ToastType.INFO: {
            "bg": (45, 115, 180, 240),
            "border": (60, 145, 230, 255),
            "text": (255, 255, 255, 255),
            "icon": "ℹ"
        },
    }
    
    def __init__(self, max_toasts: int = 5):
        self._toasts: deque[Toast] = deque(maxlen=max_toasts)
        self._next_id = 0
        self._toast_height = 50
        self._toast_width = 350
        self._toast_margin = 10
        self._toast_padding = 15
    
    def _get_toast_colors(self, toast_type: ToastType) -> dict:
        """Get colors for a toast type."""
        return self.COLORS.get(toast_type, self.COLORS[ToastType.INFO])
    
    def _create_toast_theme(self, toast_type: ToastType) -> int:
        """Create a theme for a toast."""
        colors = self._get_toast_colors(toast_type)
        
        with dpg.theme() as theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, colors["bg"])
                dpg.add_theme_color(dpg.mvThemeCol_Border, colors["border"])
                dpg.add_theme_color(dpg.mvThemeCol_Text, colors["text"])
                dpg.add_theme_style(dpg.mvStyleVar_WindowRounding, 6)
                dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 12, 10)
                dpg.add_theme_style(dpg.mvStyleVar_WindowBorderSize, 2)
        
        return theme
    
    def _calculate_position(self, index: int) -> tuple[int, int]:
        """Calculate position for a toast based on its index."""
        viewport_width = dpg.get_viewport_width()
        viewport_height = dpg.get_viewport_height()
        
        x = viewport_width - self._toast_width - self._toast_margin
        y = viewport_height - ((index + 1) * (self._toast_height + self._toast_margin)) - 40  # Account for potential status bar
        
        return x, y
    
    def show(
        self,
        message: str,
        toast_type: ToastType = ToastType.INFO,
        duration: float = 3.0
    ) -> int:
        """
        Show a toast notification.
        
        Args:
            message: The message to display
            toast_type: Type of toast (success, error, warning, info)
            duration: How long to show the toast in seconds
        
        Returns:
            The toast ID
        """
        toast_id = self._next_id
        self._next_id += 1
        
        toast = Toast(
            id=toast_id,
            message=message,
            toast_type=toast_type,
            duration=duration,
            created_at=time.time()
        )
        
        # Remove oldest toast if at max
        if len(self._toasts) >= self._toasts.maxlen:
            old_toast = self._toasts[0]
            self._close_toast(old_toast)
        
        self._toasts.append(toast)
        
        # Create the toast window
        self._create_toast_window(toast)
        
        # Reposition all toasts
        self._reposition_toasts()
        
        return toast_id
    
    def _create_toast_window(self, toast: Toast):
        """Create the visual toast window."""
        colors = self._get_toast_colors(toast.toast_type)
        x, y = self._calculate_position(len(self._toasts) - 1)
        
        tag = f"toast_{toast.id}"
        
        with dpg.window(
            label="",
            tag=tag,
            width=self._toast_width,
            height=self._toast_height,
            pos=[x, y],
            no_title_bar=True,
            no_resize=True,
            no_move=True,
            no_collapse=True,
            no_close=True,
            no_scrollbar=True,
            no_focus_on_appearing=True,
            no_bring_to_front_on_focus=True,
        ) as window:
            toast.window_id = window
            
            # Apply theme
            theme = self._create_toast_theme(toast.toast_type)
            dpg.bind_item_theme(window, theme)
            
            with dpg.group(horizontal=True):
                # Icon
                dpg.add_text(colors["icon"], color=colors["text"])
                dpg.add_spacer(width=8)
                
                # Message
                dpg.add_text(toast.message, wrap=self._toast_width - 80)
                
                # Spacer
                dpg.add_spacer(width=-1)
                
                # Close button
                close_btn = dpg.add_button(
                    label="X",
                    width=24,
                    height=24,
                    callback=lambda: self.dismiss(toast.id)
                )
                
                # Ghost button theme
                with dpg.theme() as btn_theme:
                    with dpg.theme_component(dpg.mvButton):
                        dpg.add_theme_color(dpg.mvThemeCol_Button, (0, 0, 0, 0))
                        dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (255, 255, 255, 40))
                        dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (255, 255, 255, 60))
                        dpg.add_theme_color(dpg.mvThemeCol_Text, colors["text"])
                dpg.bind_item_theme(close_btn, btn_theme)
    
    def _reposition_toasts(self):
        """Reposition all visible toasts."""
        for i, toast in enumerate(self._toasts):
            if toast.window_id and dpg.does_item_exist(toast.window_id):
                x, y = self._calculate_position(i)
                dpg.set_item_pos(toast.window_id, [x, y])
    
    def _close_toast(self, toast: Toast):
        """Close and cleanup a toast."""
        if toast.window_id and dpg.does_item_exist(toast.window_id):
            dpg.delete_item(toast.window_id)
    
    def dismiss(self, toast_id: int):
        """Dismiss a toast by ID."""
        for toast in list(self._toasts):
            if toast.id == toast_id:
                self._close_toast(toast)
                self._toasts.remove(toast)
                break
        
        # Reposition remaining toasts
        self._reposition_toasts()
    
    def update(self):
        """
        Update toast states. Call this in the render loop
        to handle auto-dismissal.
        """
        current_time = time.time()
        expired = []
        
        for toast in self._toasts:
            if current_time - toast.created_at >= toast.duration:
                expired.append(toast)
        
        for toast in expired:
            self._close_toast(toast)
            self._toasts.remove(toast)
        
        if expired:
            self._reposition_toasts()
    
    def clear_all(self):
        """Clear all toasts."""
        for toast in list(self._toasts):
            self._close_toast(toast)
        self._toasts.clear()
    
    # Convenience methods
    def success(self, message: str, duration: float = 3.0) -> int:
        """Show a success toast."""
        return self.show(message, ToastType.SUCCESS, duration)
    
    def error(self, message: str, duration: float = 5.0) -> int:
        """Show an error toast."""
        return self.show(message, ToastType.ERROR, duration)
    
    def warning(self, message: str, duration: float = 4.0) -> int:
        """Show a warning toast."""
        return self.show(message, ToastType.WARNING, duration)
    
    def info(self, message: str, duration: float = 3.0) -> int:
        """Show an info toast."""
        return self.show(message, ToastType.INFO, duration)


# Global toast manager instance
_toast_manager: Optional[ToastManager] = None


def get_toast_manager() -> ToastManager:
    """Get the global toast manager instance."""
    global _toast_manager
    if _toast_manager is None:
        _toast_manager = ToastManager()
    return _toast_manager


# Convenience functions
def toast_success(message: str, duration: float = 3.0) -> int:
    return get_toast_manager().success(message, duration)


def toast_error(message: str, duration: float = 5.0) -> int:
    return get_toast_manager().error(message, duration)


def toast_warning(message: str, duration: float = 4.0) -> int:
    return get_toast_manager().warning(message, duration)


def toast_info(message: str, duration: float = 3.0) -> int:
    return get_toast_manager().info(message, duration)
