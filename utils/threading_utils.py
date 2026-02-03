"""Threading utilities for async MongoDB operations."""
import threading
from concurrent.futures import ThreadPoolExecutor, Future
from typing import Callable, Any, Optional
from functools import wraps
from queue import Queue
import traceback


class TaskExecutor:
    """Thread pool executor for background MongoDB operations."""
    
    def __init__(self, max_workers: int = 4):
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="mongo-worker")
        self._ui_callback_queue: Queue[tuple[Callable, tuple, dict]] = Queue()
        self._shutdown = False
    
    def submit(
        self,
        func: Callable,
        *args,
        on_success: Optional[Callable[[Any], None]] = None,
        on_error: Optional[Callable[[Exception], None]] = None,
        on_complete: Optional[Callable[[], None]] = None,
        **kwargs
    ) -> Future:
        """
        Submit a task to run in background.
        
        Args:
            func: The function to execute
            *args: Arguments for the function
            on_success: Callback with result (called in UI thread via queue)
            on_error: Callback with exception (called in UI thread via queue)
            on_complete: Callback called after success or error (called in UI thread via queue)
            **kwargs: Keyword arguments for the function
        """
        def wrapper():
            try:
                result = func(*args, **kwargs)
                if on_success:
                    self._ui_callback_queue.put((on_success, (result,), {}))
            except Exception as e:
                traceback.print_exc()
                if on_error:
                    self._ui_callback_queue.put((on_error, (e,), {}))
            finally:
                if on_complete:
                    self._ui_callback_queue.put((on_complete, (), {}))
        
        return self._executor.submit(wrapper)
    
    def process_ui_callbacks(self):
        """
        Process pending UI callbacks. Call this from the main UI thread
        (e.g., in the render loop or via a timer).
        """
        while not self._ui_callback_queue.empty():
            try:
                callback, args, kwargs = self._ui_callback_queue.get_nowait()
                callback(*args, **kwargs)
            except Exception:
                traceback.print_exc()
    
    def shutdown(self, wait: bool = True):
        """Shutdown the executor."""
        self._shutdown = True
        self._executor.shutdown(wait=wait)


class DebouncedCallback:
    """Debounce rapid calls to a callback (useful for search inputs)."""
    
    def __init__(self, callback: Callable, delay: float = 0.3):
        self._callback = callback
        self._delay = delay
        self._timer: Optional[threading.Timer] = None
        self._lock = threading.Lock()
    
    def __call__(self, *args, **kwargs):
        with self._lock:
            if self._timer:
                self._timer.cancel()
            
            self._timer = threading.Timer(
                self._delay,
                lambda: self._callback(*args, **kwargs)
            )
            self._timer.start()
    
    def cancel(self):
        """Cancel pending callback."""
        with self._lock:
            if self._timer:
                self._timer.cancel()
                self._timer = None


class ThrottledCallback:
    """Throttle calls to a callback (max once per interval)."""
    
    def __init__(self, callback: Callable, interval: float = 0.5):
        self._callback = callback
        self._interval = interval
        self._last_call = 0.0
        self._lock = threading.Lock()
    
    def __call__(self, *args, **kwargs):
        import time
        
        with self._lock:
            now = time.time()
            if now - self._last_call >= self._interval:
                self._last_call = now
                self._callback(*args, **kwargs)


def run_async(executor: TaskExecutor):
    """Decorator to run a function asynchronously."""
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, on_success=None, on_error=None, on_complete=None, **kwargs):
            return executor.submit(
                func, *args,
                on_success=on_success,
                on_error=on_error,
                on_complete=on_complete,
                **kwargs
            )
        return wrapper
    return decorator


# Global executor instance
_task_executor: Optional[TaskExecutor] = None


def get_task_executor() -> TaskExecutor:
    """Get the global task executor instance."""
    global _task_executor
    if _task_executor is None:
        _task_executor = TaskExecutor()
    return _task_executor


def shutdown_executor():
    """Shutdown the global executor."""
    global _task_executor
    if _task_executor:
        _task_executor.shutdown()
        _task_executor = None
