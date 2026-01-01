"""Tests for core functionality."""

import asyncio
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from metadevdroid.core.config import (
    AgentConfig,
    APISettings,
    ChromaDBConfig,
    ConfigManager,
    DatabaseConfig,
    Environment,
    LangChainConfig,
    LoggingConfig,
    OllamaConfig,
    RedisConfig,
    RuntimeSettings,
    SecurityConfig,
    load_config,
    get_config,
    reload_config,
)
from metadevdroid.core.exceptions import (
    AgentError,
    AgentExecutionError,
    AgentNotFoundError,
    APIError,
    ConfigurationError,
    DatabaseError,
    ErrorCode,
    ErrorContext,
    MemoryConnectionError,
    MemoryError,
    MetaDevDroidException,
    ResourceAlreadyExistsError,
    ResourceNotFoundError,
    RuntimeError as MetaDevDroidRuntimeError,
    ValidationError,
    handle_exception,
)
from metadevdroid.core.logging import (
    LogLevel,
    LogFormat,
    PerformanceLogger,
    RequestLogger,
    clear_request_id,
    get_logger,
    get_request_id,
    logger_context,
    request_context,
    set_request_id,
    setup_logging,
    setup_logging_for_environment,
    setup_logging_for_tests,
)
from metadevdroid.core.utils import (
    AsyncRateLimiter,
    CircuitBreaker,
    LRUCache,
    TokenBucket,
    TimingStats,
    RetryStats,
    async_retry,
    async_timer,
    format_timestamp,
    generate_id,
    parse_timestamp,
    retry,
    sanitize_string,
    timing,
    timer,
    truncate_string,
    validate_required_fields,
    validate_type,
)


# ==================== Exception Tests ====================


class TestErrorCodes:
    """Test error codes enum."""

    def test_error_code_values(self):
        """Test that error codes have correct values."""
        assert ErrorCode.GENERAL_ERROR == "MDD-0001"
        assert ErrorCode.VALIDATION_FAILED == "MDD-0101"
        assert ErrorCode.CONFIG_MISSING == "MDD-0201"
        assert ErrorCode.OPERATION_FAILED == "MDD-0304"
        assert ErrorCode.AGENT_EXECUTION_FAILED == "MDD-0403"
        assert ErrorCode.MEMORY_READ_FAILED == "MDD-0502"
        assert ErrorCode.DATABASE_CONNECTION_FAILED == "MDD-0601"
        assert ErrorCode.API_REQUEST_FAILED == "MDD-0701"


class TestErrorContext:
    """Test ErrorContext class."""

    def test_context_creation(self):
        """Test creating error context."""
        ctx = ErrorContext(
            operation="test_operation",
            user_id="user123",
            session_id="session456",
        )
        assert ctx.operation == "test_operation"
        assert ctx.user_id == "user123"
        assert ctx.session_id == "session456"

    def test_context_to_dict(self):
        """Test converting context to dictionary."""
        ctx = ErrorContext(
            operation="test",
            user_id="user1",
            metadata={"key": "value"},
        )
        ctx_dict = ctx.to_dict()
        assert ctx_dict["operation"] == "test"
        assert ctx_dict["user_id"] == "user1"
        assert ctx_dict["key"] == "value"

    def test_empty_context_to_dict(self):
        """Test converting empty context to dictionary."""
        ctx = ErrorContext()
        ctx_dict = ctx.to_dict()
        assert ctx_dict == {}


class TestMetaDevDroidException:
    """Test base MetaDevDroidException."""

    def test_exception_creation(self):
        """Test creating exception with message and code."""
        exc = MetaDevDroidException(
            message="Test error",
            code=ErrorCode.GENERAL_ERROR,
        )
        assert str(exc) == "[MDD-0001] Test error"
        assert exc.message == "Test error"
        assert exc.code == ErrorCode.GENERAL_ERROR

    def test_exception_with_details(self):
        """Test exception with details."""
        exc = MetaDevDroidException(
            message="Test error",
            details={"key": "value"},
        )
        assert exc.details == {"key": "value"}
        assert "Details:" in str(exc)

    def test_exception_with_context(self):
        """Test exception with error context."""
        ctx = ErrorContext(operation="test_op")
        exc = MetaDevDroidException(
            message="Test error",
            context=ctx,
        )
        assert exc.context.operation == "test_op"

    def test_exception_to_dict(self):
        """Test converting exception to dictionary."""
        exc = MetaDevDroidException(
            message="Test error",
            details={"key": "value"},
        )
        exc_dict = exc.to_dict()
        assert exc_dict["error"]["code"] == "MDD-0001"
        assert exc_dict["error"]["message"] == "Test error"
        assert exc_dict["error"]["details"] == {"key": "value"}

    def test_exception_with_context(self):
        """Test adding context to exception."""
        exc = MetaDevDroidException(message="Test error")
        new_exc = exc.with_context(operation="new_op", user_id="user1")
        assert new_exc.context.operation == "new_op"
        assert new_exc.context.user_id == "user1"


class TestValidationError:
    """Test ValidationError."""

    def test_validation_error_creation(self):
        """Test creating validation error."""
        exc = ValidationError(
            message="Invalid field",
            field="email",
            value="invalid",
        )
        assert exc.code == ErrorCode.VALIDATION_FAILED
        assert exc.details["field"] == "email"
        assert exc.details["value"] == "invalid"


class TestConfigurationError:
    """Test ConfigurationError."""

    def test_config_missing_error(self):
        """Test configuration missing error."""
        exc = ConfigurationError(
            message="Configuration is missing",
            config_key="api_key",
        )
        assert exc.code == ErrorCode.CONFIG_MISSING
        assert exc.details["config_key"] == "api_key"


class TestRuntimeErrors:
    """Test runtime-related errors."""

    def test_runtime_error(self):
        """Test RuntimeError."""
        exc = MetaDevDroidRuntimeError(
            message="Operation failed",
            operation="test_operation",
        )
        assert exc.code == ErrorCode.OPERATION_FAILED
        assert exc.context.operation == "test_operation"

    def test_resource_not_found(self):
        """Test ResourceNotFoundError."""
        exc = ResourceNotFoundError(
            message="User not found",
            resource_type="user",
            resource_id="123",
        )
        assert exc.code == ErrorCode.RESOURCE_NOT_FOUND
        assert exc.details["resource_type"] == "user"
        assert exc.context.resource_id == "123"

    def test_resource_already_exists(self):
        """Test ResourceAlreadyExistsError."""
        exc = ResourceAlreadyExistsError(
            message="User already exists",
            resource_type="user",
            resource_id="123",
        )
        assert exc.code == ErrorCode.RESOURCE_ALREADY_EXISTS


class TestAgentErrors:
    """Test agent-related errors."""

    def test_agent_error(self):
        """Test AgentError."""
        exc = AgentError(
            message="Agent failed",
            agent_id="agent1",
            agent_type="CodeAgent",
        )
        assert exc.code == ErrorCode.AGENT_EXECUTION_FAILED
        assert exc.details["agent_id"] == "agent1"
        assert exc.details["agent_type"] == "CodeAgent"

    def test_agent_not_found(self):
        """Test AgentNotFoundError."""
        exc = AgentNotFoundError(
            message="Agent not found",
            agent_id="nonexistent",
        )
        assert exc.code == ErrorCode.AGENT_NOT_FOUND


class TestMemoryErrors:
    """Test memory-related errors."""

    def test_memory_error(self):
        """Test MemoryError."""
        exc = MemoryError(
            message="Memory operation failed",
            memory_type="vector_store",
            operation="search",
        )
        assert exc.code == ErrorCode.MEMORY_READ_FAILED
        assert exc.details["memory_type"] == "vector_store"
        assert exc.details["operation"] == "search"

    def test_memory_connection_error(self):
        """Test MemoryConnectionError."""
        exc = MemoryConnectionError(
            message="Cannot connect to Redis",
            memory_type="redis",
        )
        assert exc.code == ErrorCode.MEMORY_CONNECTION_FAILED


class TestDatabaseError:
    """Test DatabaseError."""

    def test_database_error(self):
        """Test DatabaseError."""
        exc = DatabaseError(
            message="Query failed",
            operation="SELECT",
            query="SELECT * FROM users",
        )
        assert exc.code == ErrorCode.DATABASE_CONNECTION_FAILED
        assert exc.details["operation"] == "SELECT"
        assert exc.details["query"] == "SELECT * FROM users"


class TestAPIError:
    """Test APIError."""

    def test_api_error(self):
        """Test APIError."""
        exc = APIError(
            message="Request failed",
            status_code=500,
            endpoint="/api/v1/users",
        )
        assert exc.code == ErrorCode.API_REQUEST_FAILED
        assert exc.details["status_code"] == 500
        assert exc.details["endpoint"] == "/api/v1/users"


class TestExceptionHandling:
    """Test exception handling utilities."""

    def test_handle_mdd_exception(self):
        """Test handling already a MetaDevDroidException."""
        exc = MetaDevDroidException(message="Test error")
        handled = handle_exception(exc)
        assert handled is exc

    def test_handle_timeout_error(self):
        """Test handling TimeoutError."""
        exc = TimeoutError("Operation timed out")
        handled = handle_exception(exc)
        assert isinstance(handled, MetaDevDroidException)
        assert handled.code == ErrorCode.TIMEOUT_ERROR

    def test_handle_generic_exception(self):
        """Test handling generic exception."""
        exc = ValueError("Invalid value")
        handled = handle_exception(exc)
        assert isinstance(handled, MetaDevDroidException)
        assert handled.code == ErrorCode.INTERNAL_ERROR


# ==================== Logging Tests ====================


class TestLogLevel:
    """Test LogLevel enum."""

    def test_log_level_values(self):
        """Test log level values."""
        assert LogLevel.DEBUG.value == "DEBUG"
        assert LogLevel.INFO.value == "INFO"
        assert LogLevel.ERROR.value == "ERROR"


class TestLogFormat:
    """Test LogFormat enum."""

    def test_log_format_values(self):
        """Test log format values."""
        assert LogFormat.JSON.value == "json"
        assert LogFormat.CONSOLE.value == "console"
        assert LogFormat.PLAIN.value == "plain"


class TestRequestID:
    """Test request ID management."""

    def test_set_and_get_request_id(self):
        """Test setting and getting request ID."""
        rid = set_request_id("test-request-123")
        assert rid == "test-request-123"
        assert get_request_id() == "test-request-123"

    def test_generate_request_id(self):
        """Test generating request ID."""
        rid = set_request_id()
        assert rid is not None
        assert len(rid) > 0
        assert get_request_id() == rid

    def test_clear_request_id(self):
        """Test clearing request ID."""
        set_request_id("test")
        clear_request_id()
        assert get_request_id() == ""

    def test_request_context_manager(self):
        """Test request context manager."""
        with request_context("req-123", user_id="user1"):
            assert get_request_id() == "req-123"
        assert get_request_id() == ""


class TestLoggerSetup:
    """Test logger setup."""

    def test_setup_logging_default(self):
        """Test setting up logging with defaults."""
        setup_logging()
        logger = get_logger("test")
        assert logger is not None

    def test_setup_logging_for_tests(self):
        """Test setting up logging for tests."""
        setup_logging_for_tests()
        logger = get_logger("test_logger")
        assert logger is not None

    def test_setup_logging_for_environment_local(self):
        """Test setting up logging for local environment."""
        setup_logging_for_environment("local")
        logger = get_logger("test")
        assert logger is not None

    def test_setup_logging_for_environment_production(self):
        """Test setting up logging for production environment."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_file = os.path.join(tmpdir, "test.log")
            os.environ["METADEV_DROID_LOG_FILE"] = log_file
            setup_logging_for_environment("production")
            logger = get_logger("test")
            assert logger is not None
            os.environ.pop("METADEV_DROID_LOG_FILE", None)


class TestPerformanceLogger:
    """Test PerformanceLogger."""

    def test_performance_logger_success(self):
        """Test performance logger for successful operation."""
        logger = get_logger("test")
        with PerformanceLogger(logger, "test_operation"):
            pass

    def test_performance_logger_with_error(self):
        """Test performance logger with error."""
        logger = get_logger("test")
        with pytest.raises(ValueError):
            with PerformanceLogger(logger, "test_operation"):
                raise ValueError("Test error")


class TestRequestLogger:
    """Test RequestLogger."""

    def test_request_logger_success(self):
        """Test request logger for successful request."""
        logger = get_logger("test")
        with RequestLogger(logger, request_id="req-123"):
            pass

    def test_request_logger_with_error(self):
        """Test request logger with error."""
        logger = get_logger("test")
        with pytest.raises(ValueError):
            with RequestLogger(logger, request_id="req-123"):
                raise ValueError("Test error")


# ==================== Configuration Tests ====================


class TestEnvironment:
    """Test Environment enum."""

    def test_environment_values(self):
        """Test environment values."""
        assert Environment.LOCAL.value == "local"
        assert Environment.DEVELOPMENT.value == "dev"
        assert Environment.PRODUCTION.value == "production"


class TestRuntimeSettings:
    """Test RuntimeSettings."""

    def test_default_settings(self):
        """Test creating default settings."""
        settings = RuntimeSettings()
        assert settings.app_name == "MetaDevDroid"
        assert settings.environment == Environment.LOCAL
        assert settings.debug is True

    def test_settings_to_dict(self):
        """Test converting settings to dictionary."""
        settings = RuntimeSettings(app_name="TestApp")
        settings_dict = settings.to_dict()
        assert settings_dict["app_name"] == "TestApp"

    def test_settings_from_yaml(self, tmp_path):
        """Test loading settings from YAML."""
        config_file = tmp_path / "config.yaml"
        config_file.write_text("app_name: TestApp\nenvironment: production\n")

        settings = RuntimeSettings.load_from_yaml(config_file)
        assert settings.app_name == "TestApp"
        assert settings.environment == Environment.PRODUCTION

    def test_settings_from_json(self, tmp_path):
        """Test loading settings from JSON."""
        config_file = tmp_path / "config.json"
        config_file.write_text('{"app_name": "TestApp", "environment": "dev"}')

        settings = RuntimeSettings.load_from_json(config_file)
        assert settings.app_name == "TestApp"
        assert settings.environment == Environment.DEVELOPMENT

    def test_settings_to_yaml(self, tmp_path):
        """Test saving settings to YAML."""
        settings = RuntimeSettings(app_name="TestApp")
        config_file = tmp_path / "config.yaml"
        settings.to_yaml(config_file)

        assert config_file.exists()
        loaded = RuntimeSettings.load_from_yaml(config_file)
        assert loaded.app_name == "TestApp"


class TestConfigSubSections:
    """Test configuration sub-sections."""

    def test_database_config(self):
        """Test DatabaseConfig."""
        config = DatabaseConfig(url="postgresql://localhost/mydb")
        assert config.url == "postgresql://localhost/mydb"
        assert config.pool_size == 5

    def test_redis_config(self):
        """Test RedisConfig."""
        config = RedisConfig(url="redis://localhost:6380")
        assert config.url == "redis://localhost:6380"
        assert config.db == 0

    def test_logging_config(self):
        """Test LoggingConfig."""
        config = LoggingConfig(level=LogLevel.DEBUG, format="console")
        assert config.level == LogLevel.DEBUG
        assert config.format == "console"

    def test_agent_config(self):
        """Test AgentConfig."""
        config = AgentConfig(temperature=0.5)
        assert config.temperature == 0.5
        assert config.max_tokens == 1000


class TestConfigManager:
    """Test ConfigManager."""

    def test_load_default_config(self):
        """Test loading default configuration."""
        config = ConfigManager()
        settings = config.load()
        assert isinstance(settings, RuntimeSettings)

    def test_get_settings(self):
        """Test getting settings after loading."""
        config = ConfigManager()
        config.load()
        settings = config.get_settings()
        assert isinstance(settings, RuntimeSettings)

    def test_reload_config(self):
        """Test reloading configuration."""
        config = ConfigManager()
        config.load()
        settings1 = config.get_settings()
        settings2 = config.reload()
        assert isinstance(settings2, RuntimeSettings)


# ==================== Utility Tests ====================


class TestValidationHelpers:
    """Test validation helper functions."""

    def test_validate_required_fields_success(self):
        """Test validating required fields - success."""
        data = {"name": "John", "email": "john@example.com"}
        validate_required_fields(data, ["name", "email"])

    def test_validate_required_fields_failure(self):
        """Test validating required fields - failure."""
        data = {"name": "John"}
        with pytest.raises(ValueError, match="Missing required fields"):
            validate_required_fields(data, ["name", "email"])

    def test_validate_type_success(self):
        """Test validating type - success."""
        result = validate_type(42, int, "age")
        assert result == 42

    def test_validate_type_failure(self):
        """Test validating type - failure."""
        with pytest.raises(TypeError, match="Expected age to be int"):
            validate_type("42", int, "age")

    def test_validate_type_multiple_types(self):
        """Test validating type with multiple options."""
        result = validate_type(42, (int, float), "value")
        assert result == 42


class TestStringUtilities:
    """Test string utility functions."""

    def test_generate_id_default(self):
        """Test generating ID without prefix."""
        uid = generate_id()
        assert isinstance(uid, str)
        assert len(uid) > 0

    def test_generate_id_with_prefix(self):
        """Test generating ID with prefix."""
        uid = generate_id(prefix="test")
        assert uid.startswith("test_")

    def test_sanitize_string(self):
        """Test sanitizing string."""
        result = sanitize_string("  test string  ")
        assert result == "test string"

    def test_sanitize_string_truncate(self):
        """Test sanitizing and truncating string."""
        result = sanitize_string("x" * 300, max_length=100)
        assert len(result) == 100

    def test_truncate_string_no_truncation(self):
        """Test truncating string without actual truncation."""
        result = truncate_string("hello", 10)
        assert result == "hello"

    def test_truncate_string_with_truncation(self):
        """Test truncating string with actual truncation."""
        result = truncate_string("hello world", 8)
        assert result == "hello..."

    def test_format_timestamp_default(self):
        """Test formatting current timestamp."""
        result = format_timestamp()
        assert isinstance(result, str)

    def test_format_timestamp_iso(self):
        """Test formatting timestamp in ISO format."""
        dt = datetime(2024, 1, 1, 12, 0, 0)
        result = format_timestamp(dt, iso_format=True)
        assert "2024-01-01" in result

    def test_parse_timestamp_iso(self):
        """Test parsing ISO timestamp."""
        result = parse_timestamp("2024-01-01T12:00:00")
        assert isinstance(result, datetime)
        assert result.year == 2024


class TestRetryStats:
    """Test RetryStats."""

    def test_retry_stats_creation(self):
        """Test creating RetryStats."""
        stats = RetryStats()
        assert stats.total_attempts == 0
        assert stats.successful_attempts == 0


class TestTimingStats:
    """Test TimingStats."""

    def test_timing_stats_creation(self):
        """Test creating TimingStats."""
        stats = TimingStats()
        assert stats.start_time > 0
        assert stats.duration == 0.0

    def test_timing_stats_finish(self):
        """Test finishing timing stats."""
        stats = TimingStats()
        import time

        time.sleep(0.01)
        stats.finish()
        assert stats.duration > 0


class TestLRUCache:
    """Test LRUCache."""

    def test_cache_set_and_get(self):
        """Test setting and getting cache items."""
        cache = LRUCache(max_size=10)
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"

    def test_cache_get_default(self):
        """Test getting non-existent item with default."""
        cache = LRUCache()
        result = cache.get("nonexistent", default="default")
        assert result == "default"

    def test_cache_eviction(self):
        """Test cache eviction when full."""
        cache = LRUCache(max_size=2)
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")
        assert cache.get("key1") is None
        assert cache.get("key2") == "value2"
        assert cache.get("key3") == "value3"

    def test_cache_clear(self):
        """Test clearing cache."""
        cache = LRUCache()
        cache.set("key1", "value1")
        cache.clear()
        assert cache.get("key1") is None
        assert cache.size() == 0


class TestRetryDecorator:
    """Test retry decorator."""

    def test_retry_success_on_first_attempt(self):
        """Test retry with success on first attempt."""
        call_count = 0

        @retry(max_attempts=3)
        def test_func():
            nonlocal call_count
            call_count += 1
            return "success"

        result = test_func()
        assert result == "success"
        assert call_count == 1

    def test_retry_success_on_second_attempt(self):
        """Test retry with success on second attempt."""
        call_count = 0

        @retry(max_attempts=3)
        def test_func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("Temporary error")
            return "success"

        result = test_func()
        assert result == "success"
        assert call_count == 2

    def test_retry_all_attempts_fail(self):
        """Test retry when all attempts fail."""
        @retry(max_attempts=3)
        def test_func():
            raise ValueError("Persistent error")

        with pytest.raises(ValueError, match="Persistent error"):
            test_func()


class TestAsyncRetryDecorator:
    """Test async retry decorator."""

    @pytest.mark.asyncio
    async def test_async_retry_success_on_first_attempt(self):
        """Test async retry with success on first attempt."""
        call_count = 0

        @async_retry(max_attempts=3)
        async def test_func():
            nonlocal call_count
            call_count += 1
            return "success"

        result = await test_func()
        assert result == "success"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_async_retry_success_on_second_attempt(self):
        """Test async retry with success on second attempt."""
        call_count = 0

        @async_retry(max_attempts=3)
        async def test_func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("Temporary error")
            return "success"

        result = await test_func()
        assert result == "success"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_async_retry_all_attempts_fail(self):
        """Test async retry when all attempts fail."""
        @async_retry(max_attempts=3)
        async def test_func():
            raise ValueError("Persistent error")

        with pytest.raises(ValueError, match="Persistent error"):
            await test_func()


class TestTimingDecorator:
    """Test timing decorator."""

    def test_timing_decorator(self):
        """Test timing decorator."""
        @timing()
        def test_func():
            return "result"

        result = test_func()
        assert result == "result"


class TestTimerContextManager:
    """Test timer context manager."""

    def test_timer_context_manager(self):
        """Test timer context manager."""
        with timer("test_operation"):
            pass

    def test_async_timer_context_manager(self):
        """Test async timer context manager."""
        async def test_async():
            async with async_timer("test_operation"):
                await asyncio.sleep(0.01)

        asyncio.run(test_async())


class TestAsyncRateLimiter:
    """Test AsyncRateLimiter."""

    @pytest.mark.asyncio
    async def test_rate_limiter_acquire(self):
        """Test acquiring from rate limiter."""
        limiter = AsyncRateLimiter(rate_limit=5, time_window=1.0)
        for _ in range(5):
            await limiter.acquire()

    @pytest.mark.asyncio
    async def test_rate_limiter_replenish(self):
        """Test rate limiter replenishes tokens."""
        limiter = AsyncRateLimiter(rate_limit=2, time_window=1.0)
        await limiter.acquire()
        await limiter.acquire()

        # Wait for replenishment
        await asyncio.sleep(1.1)
        await limiter.acquire()


class TestTokenBucket:
    """Test TokenBucket."""

    @pytest.mark.asyncio
    async def test_token_bucket_acquire(self):
        """Test acquiring from token bucket."""
        bucket = TokenBucket(capacity=5, refill_rate=1.0)
        assert await bucket.acquire(3)
        assert await bucket.acquire(2)
        assert not await bucket.acquire(1)


class TestCircuitBreaker:
    """Test CircuitBreaker."""

    @pytest.mark.asyncio
    async def test_circuit_breaker_success(self):
        """Test circuit breaker with successful call."""
        breaker = CircuitBreaker(failure_threshold=3)

        async def test_func():
            return "success"

        result = await breaker.call(test_func)
        assert result == "success"

    @pytest.mark.asyncio
    async def test_circuit_breaker_open_after_failures(self):
        """Test circuit breaker opens after failures."""
        breaker = CircuitBreaker(failure_threshold=2)

        async def test_func():
            raise ValueError("Test error")

        # Fail twice to open circuit
        with pytest.raises(ValueError):
            await breaker.call(test_func)
        with pytest.raises(ValueError):
            await breaker.call(test_func)

        # Circuit should be open
        with pytest.raises(RuntimeError, match="Circuit breaker is open"):
            await breaker.call(test_func)


# ==================== Integration Tests ====================


class TestCoreIntegration:
    """Integration tests for core components."""

    def test_exception_with_logging(self):
        """Test exception handling with logging."""
        setup_logging_for_tests()
        logger = get_logger("test")

        exc = MetaDevDroidException(
            message="Test error",
            context=ErrorContext(operation="test"),
        )
        logger.error("test_error", error=exc.to_dict())

    def test_config_with_logging(self):
        """Test configuration with logging integration."""
        setup_logging_for_tests()
        config = load_config()
        logger = get_logger("config_test")
        logger.info("config_loaded", environment=config.environment.value)

    def test_validation_with_retry(self):
        """Test validation with retry logic."""
        attempt_count = 0

        @retry(max_attempts=3)
        def validate_data():
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < 2:
                raise ValidationError("Invalid data")
            return "valid"

        result = validate_data()
        assert result == "valid"
        assert attempt_count == 2
