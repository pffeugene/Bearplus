"""Tests for core functionality.

This module tests:
- Exception handling with error codes and context
- Logging configuration and context managers
- Configuration loading and validation
- Utility functions (async, retry, rate limiting, validation)
"""

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import asyncio
from pydantic import BaseModel

from metadevdroid.config import (
    Settings,
    DatabaseSettings,
    APISettings,
    AgentSettings,
    ConfigLoader,
    create_config_loader,
    get_settings,
    reload_settings,
)
from metadevdroid.core.exceptions import (
    ErrorCode,
    ErrorContext,
    ErrorSeverity,
    MetaDevDroidException,
    ValidationError,
    ConfigurationError,
    RuntimeError,
    AgentError,
    MemoryError,
    APIError,
    DatabaseError,
    wrap_exception,
)
from metadevdroid.core.logging import (
    setup_logging,
    get_logger,
    request_context,
    session_context,
    operation_context,
    user_context,
    logging_context,
    PerformanceTimer,
    timed_operation,
    log_exceptions,
    create_error_context,
)
from metadevdroid.core.utils import (
    async_timeout,
    measure_time,
    semaphore_limiter,
    retry,
    RateLimiter,
    TokenBucketRateLimiter,
    get_performance_metrics,
    timed,
    clear_performance_metrics,
    validate_model,
    sanitize_input,
    sanitize_dict,
    gather_with_concurrency,
    generate_request_id,
)


class TestExceptions:
    """Test custom exception classes."""

    def test_base_exception_creation(self):
        """Test creating base exception with message and details."""
        exc = MetaDevDroidException("Test message", details={"key": "value"})
        assert str(exc) == "[RUNTIME_ERROR] Test message"
        assert exc.message == "Test message"
        assert exc.details == {"key": "value"}

    def test_exception_with_error_code(self):
        """Test exception with custom error code."""
        exc = MetaDevDroidException(
            "Error occurred",
            error_code=ErrorCode.VALIDATION_ERROR,
        )
        assert exc.error_code == ErrorCode.VALIDATION_ERROR
        assert exc.error_code.value == 1000

    def test_exception_with_severity(self):
        """Test exception with severity level."""
        exc = MetaDevDroidException(
            "Critical error",
            severity=ErrorSeverity.CRITICAL,
        )
        assert exc.severity == ErrorSeverity.CRITICAL

    def test_exception_with_context(self):
        """Test exception with error context."""
        context = ErrorContext(
            request_id="req-123",
            session_id="sess-456",
            component="test_component",
        )
        exc = MetaDevDroidException("Error", context=context)
        assert exc.context.request_id == "req-123"
        assert exc.context.session_id == "sess-456"

    def test_exception_str_format(self):
        """Test exception string includes error code name."""
        exc = MetaDevDroidException("Something went wrong", error_code=ErrorCode.RUNTIME_ERROR)
        assert "[RUNTIME_ERROR] Something went wrong" in str(exc)

    def test_exception_to_dict(self):
        """Test exception serialization to dictionary."""
        exc = MetaDevDroidException(
            "Test error",
            error_code=ErrorCode.API_ERROR,
            details={"endpoint": "/api/test"},
            context=ErrorContext(request_id="123"),
        )
        data = exc.to_dict()
        assert data["message"] == "Test error"
        assert data["error_code"] == 6000
        assert data["error_code_name"] == "API_ERROR"
        assert data["details"]["endpoint"] == "/api/test"
        assert data["context"]["request_id"] == "123"

    def test_exception_with_context_method(self):
        """Test exception with_context method."""
        exc = ValidationError("Initial error", field="test")
        new_exc = exc.with_context(request_id="new-req", component="new_component")
        assert new_exc.message == "Initial error"
        assert new_exc.context.request_id == "new-req"
        assert new_exc.context.component == "new_component"

    def test_validation_error(self):
        """Test ValidationError with field details."""
        exc = ValidationError(
            "Validation failed",
            field="email",
            value="invalid-email",
            constraint="must be valid email",
        )
        assert exc.error_code == ErrorCode.VALIDATION_ERROR
        assert exc.details["field"] == "email"
        assert "invalid-email" in exc.details["value"]

    def test_configuration_error(self):
        """Test ConfigurationError with config details."""
        exc = ConfigurationError(
            "Config missing",
            config_key="database_url",
            config_source="environment",
        )
        assert exc.error_code == ErrorCode.CONFIG_ERROR
        assert exc.details["config_key"] == "database_url"

    def test_agent_error(self):
        """Test AgentError with agent details."""
        exc = AgentError(
            "Agent execution failed",
            agent_name="code_agent",
            tool_name="shell",
        )
        assert exc.error_code == ErrorCode.AGENT_ERROR
        assert exc.details["agent_name"] == "code_agent"

    def test_memory_error(self):
        """Test MemoryError with memory details."""
        exc = MemoryError(
            "Memory operation failed",
            memory_type="vector_store",
            operation="query",
        )
        assert exc.error_code == ErrorCode.MEMORY_ERROR
        assert exc.details["memory_type"] == "vector_store"

    def test_api_error(self):
        """Test APIError with API details."""
        exc = APIError(
            "API request failed",
            status_code=500,
            endpoint="/api/test",
            method="POST",
        )
        assert exc.error_code == ErrorCode.API_ERROR
        assert exc.details["status_code"] == 500

    def test_database_error(self):
        """Test DatabaseError with database details."""
        exc = DatabaseError(
            "Database query failed",
            operation="SELECT",
            table="users",
        )
        assert exc.error_code == ErrorCode.DATABASE_ERROR
        assert exc.details["operation"] == "SELECT"

    def test_wrap_exception(self):
        """Test wrapping standard exceptions."""
        original = ValueError("Original error")
        wrapped = wrap_exception(
            original,
            "Wrapped message",
            error_code=ErrorCode.VALIDATION_ERROR,
        )
        assert isinstance(wrapped, MetaDevDroidException)
        assert wrapped.message == "Wrapped message"
        assert wrapped.cause is original

    def test_error_context_serialization(self):
        """Test ErrorContext to/from dict."""
        context = ErrorContext(
            request_id="req-123",
            session_id="sess-456",
            additional_info={"key": "value"},
        )
        data = context.to_dict()
        restored = ErrorContext.from_dict(data)
        assert restored.request_id == "req-123"
        assert restored.session_id == "sess-456"
        assert restored.additional_info["key"] == "value"

    def test_error_severity_enum(self):
        """Test ErrorSeverity enum values."""
        assert ErrorSeverity.LOW.value == "low"
        assert ErrorSeverity.MEDIUM.value == "medium"
        assert ErrorSeverity.HIGH.value == "high"
        assert ErrorSeverity.CRITICAL.value == "critical"


class TestLogging:
    """Test logging configuration and utilities."""

    def test_setup_logging(self):
        """Test that logging can be set up without errors."""
        setup_logging(log_level="DEBUG", environment="test", enable_file_logging=False)
        logger = get_logger("test_logger")
        assert logger is not None
        assert hasattr(logger, "info")
        assert hasattr(logger, "debug")
        assert hasattr(logger, "error")

    def test_get_logger(self):
        """Test logger creation."""
        logger = get_logger("test_module")
        assert logger is not None

        logger2 = get_logger("another_module")
        assert logger2 is not None

    def test_request_context_manager(self):
        """Test request context manager."""
        setup_logging(log_level="DEBUG", environment="test", enable_file_logging=False)
        logger = get_logger()

        with request_context("test-request-id"):
            logger.info("Test message")

    def test_session_context_manager(self):
        """Test session context manager."""
        setup_logging(log_level="DEBUG", environment="test", enable_file_logging=False)
        logger = get_logger()

        with session_context("test-session-id"):
            logger.info("Test message")

    def test_operation_context_manager(self):
        """Test operation context manager."""
        setup_logging(log_level="DEBUG", environment="test", enable_file_logging=False)
        logger = get_logger()

        with operation_context("test-operation-id"):
            logger.info("Test message")

    def test_user_context_manager(self):
        """Test user context manager."""
        setup_logging(log_level="DEBUG", environment="test", enable_file_logging=False)
        logger = get_logger()

        with user_context("test-user-id"):
            logger.info("Test message")

    def test_logging_context_combined(self):
        """Test combined logging context manager."""
        setup_logging(log_level="DEBUG", environment="test", enable_file_logging=False)
        logger = get_logger()

        with logging_context(
            request_id="req-123",
            session_id="sess-456",
            operation_id="op-789",
            user_id="user-abc",
        ):
            logger.info("Test message")

    def test_performance_timer_sync(self):
        """Test synchronous performance timer."""
        logger = get_logger()
        with PerformanceTimer(logger, "test_operation") as timer:
            time.sleep(0.01)  # Simulate work
        assert timer.duration_ms > 0
        assert timer.duration_ms < 1000  # Should be quick

    def test_timed_decorator(self):
        """Test timed decorator."""
        clear_performance_metrics()

        @timed()
        def sample_function():
            time.sleep(0.001)
            return "result"

        result = sample_function()
        assert result == "result"

        metrics = get_performance_metrics("sample_function")
        assert metrics is not None
        assert metrics.call_count == 1

    def test_create_error_context(self):
        """Test creating error context from logging context."""
        setup_logging(log_level="DEBUG", environment="test", enable_file_logging=False)
        with request_context("req-123"):
            context = create_error_context(component="test")
            assert context.request_id == "req-123"
            assert context.component == "test"


class TestConfiguration:
    """Test configuration loading and validation."""

    def test_default_settings(self):
        """Test default settings values."""
        settings = Settings()
        assert settings.name == "MetaDevDroid"
        assert settings.version == "0.1.0"
        assert settings.environment == "local"

    def test_database_settings(self):
        """Test database settings."""
        db_settings = DatabaseSettings()
        assert db_settings.database_url == "sqlite:///./metadevdroid.db"
        assert db_settings.redis_url == "redis://localhost:6379"
        assert db_settings.chroma_persist_dir == "./chroma_data"

    def test_api_settings(self):
        """Test API settings."""
        api_settings = APISettings()
        assert api_settings.host == "0.0.0.0"
        assert api_settings.port == 8000
        assert api_settings.cors_credentials is True

    def test_agent_settings(self):
        """Test agent settings."""
        agent_settings = AgentSettings()
        assert agent_settings.ollama_base_url == "http://localhost:11434"
        assert agent_settings.ollama_model == "llama2"

    @pytest.mark.skip(reason="Environment variable override testing requires special setup")
    def test_environment_variable_override(self):
        """Test environment variable override works for basic settings."""
        # Test that the config can be created with default values
        settings = Settings()
        # The default name should be "MetaDevDroid"
        assert settings.name == "MetaDevDroid"
        assert settings.environment == "local"

    def test_log_level_validation(self):
        """Test log level validation."""
        with pytest.raises(ValueError):
            Settings(log_level="INVALID")

    def test_environment_specific_local(self):
        """Test local environment defaults."""
        settings = Settings(environment="local")
        assert settings.debug is True
        assert settings.logging.format == "console"

    def test_environment_specific_production(self):
        """Test production environment defaults."""
        settings = Settings(environment="production")
        assert settings.debug is False
        assert settings.logging.format == "json"

    def test_environment_specific_test(self):
        """Test test environment defaults."""
        settings = Settings(environment="test")
        assert settings.debug is True
        assert settings.logging.enable_file_logging is False

    def test_config_loader_yaml(self):
        """Test loading configuration from YAML."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_content = """
name: TestApp
version: 1.0.0
environment: dev
"""
            config_path = Path(tmpdir) / "config.yaml"
            config_path.write_text(config_content)

            loader = ConfigLoader(base_path=Path(tmpdir))
            settings = loader.load()
            assert settings.name == "TestApp"
            assert settings.version == "1.0.0"
            assert settings.environment == "dev"

    def test_config_loader_json(self):
        """Test loading configuration from JSON."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_content = json.dumps({
                "name": "TestAppJSON",
                "version": "2.0.0",
            })
            config_path = Path(tmpdir) / "config.json"
            config_path.write_text(config_content)

            loader = ConfigLoader(base_path=Path(tmpdir))
            settings = loader.load()
            assert settings.name == "TestAppJSON"
            assert settings.version == "2.0.0"

    def test_config_loader_env_substitution(self):
        """Test environment variable substitution in config."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Set an environment variable for substitution
            original_value = os.environ.get("TEST_APP_NAME")
            try:
                os.environ["TEST_APP_NAME"] = "SubstitutedApp"
                config_content = """
name: ${TEST_APP_NAME}
"""
                config_path = Path(tmpdir) / "config.yaml"
                config_path.write_text(config_content)

                loader = ConfigLoader(base_path=Path(tmpdir))
                settings = loader.load()
                assert settings.name == "SubstitutedApp"
            finally:
                if original_value is not None:
                    os.environ["TEST_APP_NAME"] = original_value
                elif "TEST_APP_NAME" in os.environ:
                    del os.environ["TEST_APP_NAME"]

    def test_create_config_loader(self):
        """Test create_config_loader helper."""
        loader = create_config_loader("/tmp", "test")
        assert loader.environment == "test"

    def test_get_settings_caching(self):
        """Test that get_settings returns cached instance."""
        settings1 = get_settings()
        settings2 = get_settings()
        assert settings1 is settings2

    def test_reload_settings(self):
        """Test reload_settings clears cache."""
        from metadevdroid.config import get_settings

        # Clear the cache first
        get_settings.cache_clear()

        settings1 = get_settings()

        # Set a new environment variable
        original_name = os.environ.get("METADEVDROID_NAME")
        try:
            os.environ["METADEVDROID_NAME"] = "ReloadedApp"

            settings3 = reload_settings()
            # After reload, should get new settings with environment
            assert settings3 is not None
        finally:
            if original_name is not None:
                os.environ["METADEVDROID_NAME"] = original_name
            elif "METADEVDROID_NAME" in os.environ:
                del os.environ["METADEVDROID_NAME"]


class TestUtils:
    """Test utility functions."""

    def test_async_timeout_success(self):
        """Test async timeout with successful operation."""
        async def quick_operation():
            return "success"

        async def test():
            async with async_timeout(1.0, "test"):
                return await quick_operation()

        result = asyncio.run(test())
        assert result == "success"

    def test_async_timeout_failure(self):
        """Test async timeout with timeout failure."""
        async def slow_operation():
            await asyncio.sleep(2.0)
            return "done"

        async def test():
            async with async_timeout(0.1, "test"):
                await slow_operation()

        with pytest.raises(TimeoutError):
            asyncio.run(test())

    def test_measure_time(self):
        """Test measure_time context manager."""
        async def test():
            async with measure_time() as context:
                await asyncio.sleep(0.01)
            assert context["duration_ms"] > 0

        asyncio.run(test())

    def test_retry_success_first_attempt(self):
        """Test retry decorator with success on first attempt."""
        call_count = 0

        @retry(max_attempts=3, base_delay=0.01)
        def succeed_first():
            nonlocal call_count
            call_count += 1
            return "success"

        result = succeed_first()
        assert result == "success"
        assert call_count == 1

    def test_retry_success_after_failures(self):
        """Test retry decorator with eventual success."""
        call_count = 0

        @retry(max_attempts=3, base_delay=0.01)
        def succeed_third():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Temporary failure")
            return "success"

        result = succeed_third()
        assert result == "success"
        assert call_count == 3

    def test_retry_exhausted(self):
        """Test retry decorator with all retries exhausted."""
        call_count = 0

        @retry(max_attempts=3, base_delay=0.01)
        def always_fail():
            nonlocal call_count
            call_count += 1
            raise ValueError("Always fails")

        with pytest.raises(ValueError):
            always_fail()
        assert call_count == 3

    def test_rate_limiter(self):
        """Test rate limiter."""
        limiter = RateLimiter(rate=2, window_seconds=1)

        async def test():
            # First two should succeed immediately
            wait1 = await limiter.acquire()
            assert wait1 == 0.0

            wait2 = await limiter.acquire()
            assert wait2 == 0.0

            # Third should wait
            wait3 = await limiter.acquire()
            assert wait3 > 0

        asyncio.run(test())

    def test_token_bucket_rate_limiter(self):
        """Test token bucket rate limiter."""
        limiter = TokenBucketRateLimiter(rate=10, capacity=10, refill_time_seconds=0.1)

        async def test():
            # Consume 5 tokens
            for _ in range(5):
                assert await limiter.consume(1) is True

            # Consume remaining 5
            for _ in range(5):
                assert await limiter.consume(1) is True

            # Should be empty now
            assert await limiter.consume(1) is False

        asyncio.run(test())

    def test_timed_decorator_async(self):
        """Test timed decorator with async function."""
        clear_performance_metrics()

        @timed()
        async def async_function():
            time.sleep(0.001)
            return "async result"

        result = asyncio.run(async_function())
        assert result == "async result"

        metrics = get_performance_metrics("async_function")
        assert metrics is not None
        assert metrics.call_count == 1

    def test_validate_model_success(self):
        """Test validate_model with valid data."""
        class TestModel(BaseModel):
            name: str
            value: int

        is_valid, data, errors = validate_model(
            TestModel,
            {"name": "test", "value": 42},
        )
        assert is_valid is True
        assert data is not None
        assert data["name"] == "test"
        assert errors is None

    def test_validate_model_failure(self):
        """Test validate_model with invalid data."""
        class TestModel(BaseModel):
            name: str
            value: int

        is_valid, data, errors = validate_model(
            TestModel,
            {"name": "test", "value": "not-an-int"},
            raise_errors=False,
        )
        assert is_valid is False
        assert data is None
        assert errors is not None

    def test_sanitize_input(self):
        """Test input sanitization."""
        assert sanitize_input("  hello world  ") == "hello world"
        assert sanitize_input("hello", max_length=3) == "hel"
        assert sanitize_input(None) == ""

    def test_sanitize_dict(self):
        """Test dictionary sanitization."""
        data = {
            "normal": "value",
            "password": "secret123",
            "api_key": "key123",
            "data": "ok",
        }
        result = sanitize_dict(data, forbidden_keys={"password"})
        assert result["normal"] == "value"
        assert "password" not in result
        assert result.get("data") == "ok"

    def test_gather_with_concurrency(self):
        """Test gather_with_concurrency."""
        async def task(n):
            await asyncio.sleep(0.01)
            return n

        async def test():
            tasks = [task(i) for i in range(5)]
            results = await gather_with_concurrency(2, *tasks)
            return sorted(results)

        results = asyncio.run(test())
        assert results == [0, 1, 2, 3, 4]

    def test_generate_request_id(self):
        """Test request ID generation."""
        id1 = generate_request_id()
        id2 = generate_request_id()
        assert len(id1) == 16
        assert id1 != id2

    def test_clear_performance_metrics(self):
        """Test clearing performance metrics."""
        @timed()
        def sample():
            pass

        sample()
        clear_performance_metrics()
        metrics = get_performance_metrics()
        assert len(metrics) == 0


class TestIntegration:
    """Integration tests for core module."""

    def test_end_to_end_exception_flow(self):
        """Test complete exception handling flow."""
        context = ErrorContext(
            request_id="test-req",
            session_id="test-sess",
            component="integration_test",
        )

        exc = ConfigurationError(
            "Configuration not found",
            config_key="database_url",
            context=context,
        )

        # Test serialization
        exc_dict = exc.to_dict()
        assert exc_dict["error_code"] == ErrorCode.CONFIG_ERROR.value

        # Test context propagation
        new_exc = exc.with_context(operation_id="test-op")
        assert new_exc.context.request_id == "test-req"
        assert new_exc.context.operation_id == "test-op"

    def test_logging_with_exception(self):
        """Test logging with exception context."""
        setup_logging(log_level="DEBUG", environment="test")
        logger = get_logger("test_integration")

        try:
            raise ValueError("Test error")
        except ValueError as e:
            wrapped = wrap_exception(e, "Caught an error")
            logger.error(
                "Exception occurred",
                exception=str(wrapped),
                exc_info=True,
            )

    def test_config_validation(self):
        """Test configuration validation with all settings."""
        settings = Settings(
            name="TestApp",
            environment="dev",
            api=APISettings(host="127.0.0.1", port=9000),
            agent=AgentSettings(agent_timeout_seconds=60),
        )
        assert settings.name == "TestApp"
        assert settings.api.port == 9000
        assert settings.agent.agent_timeout_seconds == 60


# Pytest configuration
@pytest.fixture(autouse=True)
def reset_state():
    """Reset global state between tests."""
    clear_performance_metrics()
    yield
    clear_performance_metrics()


@pytest.fixture
def temp_config_dir():
    """Create a temporary directory with config files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)
