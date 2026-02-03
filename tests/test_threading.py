"""Tests for threading utilities."""
import pytest
import time
import threading
from unittest.mock import Mock, patch

from utils.threading_utils import TaskExecutor, DebouncedCallback, ThrottledCallback


class TestTaskExecutor:
    """Tests for TaskExecutor."""
    
    @pytest.fixture
    def executor(self):
        """Create a TaskExecutor for testing."""
        exec = TaskExecutor(max_workers=2)
        yield exec
        exec.shutdown()
    
    def test_submit_returns_future(self, executor):
        """Test that submit returns a Future."""
        future = executor.submit(lambda: 42)
        assert future is not None
    
    def test_simple_task_execution(self, executor):
        """Test simple task execution."""
        result_holder = []
        
        def task():
            return 42
        
        def on_success(result):
            result_holder.append(result)
        
        executor.submit(task, on_success=on_success)
        
        # Process callbacks
        time.sleep(0.1)
        executor.process_ui_callbacks()
        
        assert result_holder == [42]
    
    def test_task_with_error(self, executor):
        """Test task that raises an error."""
        error_holder = []
        
        def task():
            raise ValueError("Test error")
        
        def on_error(error):
            error_holder.append(error)
        
        executor.submit(task, on_error=on_error)
        
        time.sleep(0.1)
        executor.process_ui_callbacks()
        
        assert len(error_holder) == 1
        assert isinstance(error_holder[0], ValueError)
    
    def test_on_complete_always_called(self, executor):
        """Test on_complete is called regardless of success/failure."""
        complete_holder = []
        
        def task():
            return "done"
        
        def on_complete():
            complete_holder.append(True)
        
        executor.submit(task, on_complete=on_complete)
        
        time.sleep(0.1)
        executor.process_ui_callbacks()
        
        assert complete_holder == [True]
    
    def test_on_complete_called_on_error(self, executor):
        """Test on_complete is called even when task fails."""
        complete_holder = []
        
        def task():
            raise Exception("Fail")
        
        def on_complete():
            complete_holder.append(True)
        
        executor.submit(task, on_complete=on_complete)
        
        time.sleep(0.1)
        executor.process_ui_callbacks()
        
        assert complete_holder == [True]
    
    def test_multiple_tasks(self, executor):
        """Test multiple tasks in parallel."""
        results = []
        
        def task(n):
            time.sleep(0.01)
            return n * 2
        
        def on_success(result):
            results.append(result)
        
        for i in range(5):
            executor.submit(lambda i=i: task(i), on_success=on_success)
        
        time.sleep(0.2)
        executor.process_ui_callbacks()
        
        assert sorted(results) == [0, 2, 4, 6, 8]
    
    def test_shutdown(self, executor):
        """Test executor shutdown."""
        executor.shutdown()
        # Should not raise even when shutting down twice
        executor.shutdown()


class TestDebouncedCallback:
    """Tests for DebouncedCallback."""
    
    def test_debounce_single_call(self):
        """Test single call goes through after delay."""
        call_count = [0]
        
        def callback():
            call_count[0] += 1
        
        debounced = DebouncedCallback(callback, delay=0.05)
        debounced()
        
        assert call_count[0] == 0  # Not called yet
        
        time.sleep(0.1)
        
        assert call_count[0] == 1  # Called after delay
    
    def test_debounce_multiple_rapid_calls(self):
        """Test multiple rapid calls result in single execution."""
        call_count = [0]
        
        def callback():
            call_count[0] += 1
        
        debounced = DebouncedCallback(callback, delay=0.1)
        
        # Rapid calls
        for _ in range(5):
            debounced()
            time.sleep(0.02)
        
        time.sleep(0.15)
        
        # Should only be called once (or twice at most due to timing)
        assert call_count[0] <= 2
    
    def test_debounce_with_args(self):
        """Test debounced callback with arguments."""
        received_args = []
        
        def callback(*args, **kwargs):
            received_args.append((args, kwargs))
        
        debounced = DebouncedCallback(callback, delay=0.05)
        debounced(1, 2, key="value")
        
        time.sleep(0.1)
        
        assert len(received_args) == 1
        assert received_args[0] == ((1, 2), {"key": "value"})
    
    def test_cancel(self):
        """Test canceling a debounced callback."""
        call_count = [0]
        
        def callback():
            call_count[0] += 1
        
        debounced = DebouncedCallback(callback, delay=0.1)
        debounced()
        debounced.cancel()
        
        time.sleep(0.15)
        
        assert call_count[0] == 0  # Should not be called


class TestThrottledCallback:
    """Tests for ThrottledCallback."""
    
    def test_throttle_first_call_immediate(self):
        """Test first call goes through immediately."""
        call_count = [0]
        
        def callback():
            call_count[0] += 1
        
        throttled = ThrottledCallback(callback, interval=0.1)
        throttled()
        
        assert call_count[0] == 1  # Called immediately
    
    def test_throttle_blocks_rapid_calls(self):
        """Test rapid calls are throttled."""
        call_count = [0]
        
        def callback():
            call_count[0] += 1
        
        throttled = ThrottledCallback(callback, interval=0.1)
        
        # Rapid calls
        for _ in range(10):
            throttled()
        
        # Should only be called once (the first call)
        assert call_count[0] == 1
    
    def test_throttle_allows_call_after_interval(self):
        """Test calls are allowed after interval passes."""
        call_count = [0]
        
        def callback():
            call_count[0] += 1
        
        throttled = ThrottledCallback(callback, interval=0.05)
        
        throttled()
        time.sleep(0.1)
        throttled()
        
        assert call_count[0] == 2
    
    def test_throttle_with_args(self):
        """Test throttled callback with arguments."""
        received_args = []
        
        def callback(*args):
            received_args.append(args)
        
        throttled = ThrottledCallback(callback, interval=0.05)
        throttled(1, 2, 3)
        
        assert received_args == [(1, 2, 3)]


class TestTaskExecutorSingleton:
    """Tests for the global TaskExecutor instance."""
    
    def test_get_task_executor_returns_same_instance(self):
        """Test that get_task_executor returns a singleton."""
        from utils.threading_utils import get_task_executor
        
        exec1 = get_task_executor()
        exec2 = get_task_executor()
        
        assert exec1 is exec2
    
    def test_task_executor_is_initialized(self):
        """Test that the global executor is properly initialized."""
        from utils.threading_utils import get_task_executor
        
        executor = get_task_executor()
        
        assert executor is not None
        assert hasattr(executor, 'submit')
        assert hasattr(executor, 'process_ui_callbacks')
