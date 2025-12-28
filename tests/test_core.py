"""Comprehensive tests for core functionality."""

import asyncio
import json
import logging
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict

import pytest
import yaml
from unittest.mock import Mock, patch

from metadevdroid.core.exceptions import (
    APIError,
    AgentError,
    AgentExecutionError,
    ConfigurationError,
    ErrorCode,
    MemoryError,
    MetaDevDroidException,
    MetaDevDroidRuntimeError,
    RuntimeError,
    ValidationError,
)
from metadevdroid.core.logging import (
    clear_context,
    get_logger,
    log_performance_metric,
    set_operation_id,
    set_request_id,
    set_session_id,
    set_user_id,
    setup_logging,
)
from metadevdroid.core.config import (
    Settings,
    get_settings,
    load_settings,
    enable_hot_reload,
    disable_hot_reload,
)
from metadevdroid.core.utils import (
    AsyncTimer,
    RateLimiter,
    async_timeout,
    format_duration,
    retry,
    safe_dict_get,
    timed,
    timer,
    truncate_string,
    validate_not_empty,
    validate_not_none,
    validate_range,
    validate_type,
)


class TestExceptions:
    """Test custom exception classes."""

    def test_base_exception(self):
        exc = MetaDevDroidException(
            "Test message",
            context={"key": "value"},
        )
        assert str(exc) == "Test message"
        assert exc.message == "Test message"
        assert exc.context == {"key": "value"}
        assert exc.error_code == ErrorCode.UNKNOWN

    def test_exception_with_cause(self):
        original = ValueError("original error")
        exc = MetaDevDroidException(
            "Wrapper message",
            cause=original,
        )
        assert exc.cause is original

    def test_exception_to_dict(self):
        exc = MetaDevDroidException(
            "Test message",
            error_code=ErrorCode.VALIDATION_ERROR,
            context={"field": "test"},
        )
        result = exc.to_dict()
        assert result["error"] == "MetaDevDroidException"
        assert result["message"] == "Test message"
        assert result["code"] == ErrorCode.VALIDATION_ERROR.value
        assert result["context"] == {"field": "test"}

    def test_exception_with_context(self):
        exc = MetaDevDroidException("Test", context={"a": 1})
        exc2 = exc.with_context(b=2)
        assert exc2.context == {"a": 1, "b": 2}

    def test_validation_error(self):
        exc = ValidationError("Invalid value")
        assert isinstance(exc, MetaDevDroidException)
        assert exc.error_code == ErrorCode.VALIDATION_ERROR

    def test_configuration_error(self):
        exc = ConfigurationError("Config missing")
        assert isinstance(exc, MetaDevDroidException)
        assert exc.error_code == ErrorCode.CONFIGURATION_ERROR

    def test_runtime_error(self):
        exc = RuntimeError("Runtime failed")
        assert isinstance(exc, MetaDevDroidException)
        assert exc.error_code == ErrorCode.RUNTIME_ERROR

    def test_agent_error(self):
        exc = AgentError("Agent failed")
        assert isinstance(exc, MetaDevDroidException)
        assert exc.error_code == ErrorCode.AGENT_ERROR

    def test_agent_execution_error(self):
        exc = AgentExecutionError("Execution failed")
        assert isinstance(exc, AgentError)
        assert exc.error_code == ErrorCode.AGENT_EXECUTION_ERROR

    def test_memory_error(self):
        exc = MemoryError("Memory operation failed")
        assert isinstance(exc, MetaDevDroidException)
        assert exc.error_code == ErrorCode.MEMORY_ERROR

    def test_api_error(self):
        exc = APIError("API request failed")
        assert isinstance(exc, MetaDevDroidException)
        assert exc.error_code == ErrorCode.API_ERROR

    def test_context_propagation(self):
        inner = ValidationError("Inner", context={"field": "test"})
        outer = RuntimeError("Outer", context={"operation": "op"}, cause=inner)
        assert outer.context["field"] == "test"
        assert outer.context["operation"] == "op"


class TestLogging:
    """Test logging setup and utilities."""

    def test_logging_setup(self):
        setup_logging()
        logger = get_logger("test_logger")
        assert logger is not None

    def test_get_logger(self):
        logger = get_logger("test_module")
        assert logger is not None
        assert hasattr(logger, "info")
        assert hasattr(logger, "debug")
        assert hasattr(logger, "error")

    def test_context_variables(self):
        clear_context()
        set_request_id("req-123")
        set_session_id("sess-456")
        set_user_id("user-789")
        set_operation_id("op-abc")

        # Context is now set in context vars
        # Just verify no errors
        clear_context()

    def test_log_performance_metric(self):
        log_performance_metric("test_op", 1.234, {"extra": "data"})

    def test_logging_with_different_levels(self):
        for level in ["DEBUG", "INFO", "WARNING", "ERROR"]:
            setup_logging(log_level=level)
            logger = get_logger("test")
            assert logger is not None


class TestConfiguration:
    """Test configuration management."""

    def test_default_settings(self):
        settings = Settings()
        assert settings.app_name == "MetaDevDroid"
        assert settings.environment == "local"

    def test_settings_nested_structure(self):
        settings = Settings()
        assert hasattr(settings, "storage")
        assert hasattr(settings, "api")
        assert hasattr(settings, "logging")
        assert hasattr(settings, "agents")
        assert hasattr(settings, "security")

    def test_backwards_compatible_properties(self):
        settings = Settings()
        assert settings.host == settings.api.host
        assert settings.port == settings.api.port
        assert settings.redis_url == settings.storage.redis_url
        assert settings.ollama_base_url == settings.agents.ollama_base_url
        assert settings.log_level == settings.logging.level

    def test_load_settings_from_yaml(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(
                {
                    "app_name": "TestApp",
                    "api": {"host": "127.0.0.1", "port": 9000},
                    "logging": {"level": "DEBUG"},
                },
                f,
            )
            yaml_file = f.name

        try:
            settings = load_settings(config_file=yaml_file)
            assert settings.app_name == "TestApp"
            assert settings.api.host == "127.0.0.1"
            assert settings.api.port == 9000
            assert settings.logging.level == "DEBUG"
        finally:
            os.unlink(yaml_file)

    def test_load_settings_from_json(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(
                {
                    "app_name": "TestApp",
                    "api": {"host": "127.0.0.1", "port": 9000},
                },
                f,
            )
            json_file = f.name

        try:
            settings = load_settings(config_file=json_file)
            assert settings.app_name == "TestApp"
            assert settings.api.port == 9000
        finally:
            os.unlink(json_file)

    def test_environment_specific_config(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(
                {
                    "local": {"api": {"port": 8000}},
                    "production": {"api": {"port": 80}},
                },
                f,
            )
            yaml_file = f.name

        try:
            settings_local = load_settings(config_file=yaml_file, environment="local")
            assert settings_local.api.port == 8000

            settings_prod = load_settings(config_file=yaml_file, environment="production")
            assert settings_prod.api.port == 80
        finally:
            os.unlink(yaml_file)

    def test_env_var_overrides(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump({"api": {"port": 8000}}, f)
            yaml_file = f.name

        try:
            os.environ["API__PORT"] = "9999"
            settings = load_settings(config_file=yaml_file)
            assert settings.api.port == 9999
        finally:
            os.unlink(yaml_file)
            os.environ.pop("API__PORT", None)

    def test_explicit_overrides(self):
        settings = load_settings(
            overrides={
                "app_name": "OverriddenApp",
                "api": {"port": 7777},
            }
        )
        assert settings.app_name == "OverriddenApp"
        assert settings.api.port == 7777

    def test_configuration_error_on_missing_file(self):
        with pytest.raises(ConfigurationError, match="Config file not found"):
            load_settings(config_file="/nonexistent/config.yaml")

    def test_configuration_error_on_invalid_format(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("invalid")
            txt_file = f.name

        try:
            with pytest.raises(ConfigurationError, match="Unsupported config file format"):
                load_settings(config_file=txt_file)
        finally:
            os.unlink(txt_file)

    def test_hot_reload(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump({"api": {"port": 8000}}, f)
            yaml_file = f.name

        try:
            os.environ["CONFIG_FILE"] = yaml_file
            
            reload_called = []
            def on_reload(settings):
                reload_called.append(settings)

            enable_hot_reload(config_file=yaml_file, interval_seconds=0.1, on_reload=on_reload)
            
            time.sleep(0.2)
            
            with open(yaml_file, "w") as f:
                yaml.dump({"api": {"port": 9000}}, f)
            
            time.sleep(0.3)
            
            disable_hot_reload()
            
        finally:
            os.unlink(yaml_file)
            os.environ.pop("CONFIG_FILE", None)


class TestUtils:
    """Test utility functions and decorators."""

    def test_validate_type(self):
        validate_type("test", str, "test_field")

        with pytest.raises(ValidationError, match="must be of type int"):
            validate_type("test", int, "test_field")

    def test_validate_not_none(self):
        validate_not_none("value", "test_field")

        with pytest.raises(ValidationError, match="cannot be None"):
            validate_not_none(None, "test_field")

    def test_validate_not_empty(self):
        validate_not_empty("value", "test_field")

        with pytest.raises(ValidationError, match="cannot be empty"):
            validate_not_empty("", "test_field")

        with pytest.raises(ValidationError, match="cannot be empty"):
            validate_not_empty("   ", "test_field")

    def test_validate_range(self):
        validate_range(5, min_value=0, max_value=10, field_name="test")

        with pytest.raises(ValidationError, match="must be >= 0"):
            validate_range(-1, min_value=0, field_name="test")

        with pytest.raises(ValidationError, match="must be <= 10"):
            validate_range(11, max_value=10, field_name="test")

    def test_safe_dict_get(self):
        data = {"key": "value"}
        assert safe_dict_get(data, "key") == "value"
        assert safe_dict_get(data, "missing", "default") == "default"

        with pytest.raises(ValidationError, match="Required key"):
            safe_dict_get(data, "missing", required=True)

    def test_format_duration(self):
        assert "500ms" in format_duration(0.5)
        assert "1.50s" in format_duration(1.5)
        assert "2.0m" in format_duration(120)
        assert "1.0h" in format_duration(3600)

    def test_truncate_string(self):
        text = "a" * 200
        truncated = truncate_string(text, max_length=50)
        assert len(truncated) == 50
        assert truncated.endswith("...")

        short_text = "short"
        assert truncate_string(short_text, max_length=50) == short_text

    def test_timer_context_manager(self):
        with timer("test_operation", log_result=False):
            time.sleep(0.01)

    @pytest.mark.asyncio
    async def test_async_timer(self):
        async with AsyncTimer("test_async_op", log_result=False) as t:
            await asyncio.sleep(0.01)
        assert t.elapsed is not None
        assert t.elapsed > 0

    def test_retry_decorator_success(self):
        @retry(max_attempts=3)
        def flaky_func():
            return "success"

        result = flaky_func()
        assert result == "success"

    def test_retry_decorator_eventual_success(self):
        call_count = [0]

        @retry(max_attempts=3, backoff_base=0.01)
        def flaky_func():
            call_count[0] += 1
            if call_count[0] < 2:
                raise ValueError("Temporary error")
            return "success"

        result = flaky_func()
        assert result == "success"
        assert call_count[0] == 2

    def test_retry_decorator_all_failed(self):
        @retry(max_attempts=2, backoff_base=0.01)
        def always_fails():
            raise ValueError("Always fails")

        with pytest.raises(ValueError, match="Always fails"):
            always_fails()

    @pytest.mark.asyncio
    async def test_async_retry(self):
        call_count = [0]

        @retry(max_attempts=3, backoff_base=0.01)
        async def async_flaky():
            call_count[0] += 1
            if call_count[0] < 2:
                raise ValueError("Temporary error")
            return "success"

        result = await async_flaky()
        assert result == "success"
        assert call_count[0] == 2

    def test_timed_decorator(self):
        @timed(log_args=False, log_result=False)
        def timed_func():
            time.sleep(0.01)
            return "result"

        result = timed_func()
        assert result == "result"

    @pytest.mark.asyncio
    async def test_async_timed_decorator(self):
        @timed(log_args=False, log_result=False)
        async def async_timed_func():
            await asyncio.sleep(0.01)
            return "result"

        result = await async_timed_func()
        assert result == "result"

    @pytest.mark.asyncio
    async def test_async_timeout_success(self):
        async with async_timeout(1.0, "test_op"):
            await asyncio.sleep(0.01)

    @pytest.mark.asyncio
    async def test_async_timeout_failure(self):
        with pytest.raises(MetaDevDroidRuntimeError, match="timed out"):
            async with async_timeout(0.01, "test_op"):
                await asyncio.sleep(1.0)

    @pytest.mark.asyncio
    async def test_rate_limiter(self):
        limiter = RateLimiter(rate=2, per=1.0)

        # First two should succeed immediately
        assert await limiter.acquire()
        assert await limiter.acquire()

        # Third should fail without waiting
        assert not await limiter.acquire()

    @pytest.mark.asyncio
    async def test_rate_limiter_wait(self):
        limiter = RateLimiter(rate=1, per=0.1)

        await limiter.acquire()

        start = time.time()
        await limiter.wait()
        elapsed = time.time() - start

        assert elapsed >= 0.1


class TestIntegration:
    """Integration tests for core components."""

    def test_exception_serialization_with_logging(self):
        try:
            raise ValidationError("Test error", context={"field": "test"})
        except ValidationError as e:
            logger = get_logger("test")
            error_dict = e.to_dict()
            assert error_dict["message"] == "Test error"

    def test_config_with_logging(self):
        settings = load_settings(
            overrides={"logging": {"level": "DEBUG"}}
        )
        setup_logging(log_level=settings.logging.level)
        logger = get_logger("test")
        logger.info("Test message")

    @pytest.mark.asyncio
    async def test_utilities_with_exceptions(self):
        @retry(max_attempts=2, backoff_base=0.01)
        async def failing_operation():
            raise ValidationError("Operation failed", context={"attempt": 1})

        with pytest.raises(ValidationError):
            await failing_operation()
