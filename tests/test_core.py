"""Tests for core functionality."""

import pytest
from unittest.mock import Mock, patch

from metadevdroid.core.exceptions import (
    MetaDevDroidException,
    ValidationError,
    ConfigurationError,
)
from metadevdroid.core.logging import setup_logging, get_logger


def test_custom_exceptions():
    """Test custom exception classes."""
    # Test base exception
    exc = MetaDevDroidException("Test message", {"key": "value"})
    assert str(exc) == "Test message"
    assert exc.message == "Test message"
    assert exc.details == {"key": "value"}
    
    # Test derived exceptions
    val_error = ValidationError("Validation failed")
    assert isinstance(val_error, MetaDevDroidException)
    
    config_error = ConfigurationError("Config missing")
    assert isinstance(config_error, MetaDevDroidException)


def test_logging_setup():
    """Test logging setup."""
    # Test that logging can be set up without errors
    setup_logging()
    logger = get_logger("test_logger")
    assert logger is not None
    
    # Test that logger has expected methods
    assert hasattr(logger, "info")
    assert hasattr(logger, "debug")
    assert hasattr(logger, "error")


def test_get_logger():
    """Test logger creation."""
    logger = get_logger("test_module")
    assert logger is not None
    
    # Test that different loggers can be created
    logger2 = get_logger("another_module")
    assert logger2 is not None