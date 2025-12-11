"""Tests for the utils module."""

import pytest

from src.app.utils import format_message, truncate_string, validate_name


class TestValidateName:
    """Tests for the validate_name function."""

    def test_validate_valid_name(self) -> None:
        """Test that valid names pass validation."""
        validate_name("John")
        validate_name("Mary Jane")
        validate_name("O'Brien")
        validate_name("Jean-Paul")

    def test_validate_empty_name(self) -> None:
        """Test that empty name raises ValueError."""
        with pytest.raises(ValueError, match="Name cannot be empty"):
            validate_name("")

    def test_validate_whitespace_name(self) -> None:
        """Test that whitespace-only name raises ValueError."""
        with pytest.raises(ValueError, match="Name cannot be empty"):
            validate_name("   ")

    def test_validate_invalid_characters(self) -> None:
        """Test that names with invalid characters raise ValueError."""
        with pytest.raises(ValueError, match="Name contains invalid characters"):
            validate_name("John123")

        with pytest.raises(ValueError, match="Name contains invalid characters"):
            validate_name("John@Doe")


class TestFormatMessage:
    """Tests for the format_message function."""

    def test_format_message_default_width(self) -> None:
        """Test formatting with default width."""
        result = format_message("Hello")
        assert len(result) == 50
        assert "Hello" in result

    def test_format_message_custom_width(self) -> None:
        """Test formatting with custom width."""
        result = format_message("Hi", width=20)
        assert len(result) == 20
        assert "Hi" in result

    def test_format_message_strips_whitespace(self) -> None:
        """Test that formatting strips whitespace."""
        result = format_message("  Hello  ")
        assert result.strip() == "Hello"

    def test_format_message_empty_string(self) -> None:
        """Test formatting empty string."""
        result = format_message("")
        assert result == ""

    def test_format_message_longer_than_width(self) -> None:
        """Test formatting message longer than specified width."""
        long_message = "This is a very long message"
        result = format_message(long_message, width=10)
        assert long_message in result


class TestTruncateString:
    """Tests for the truncate_string function."""

    def test_truncate_short_string(self) -> None:
        """Test that short strings are not truncated."""
        text = "Short"
        result = truncate_string(text, max_length=100)
        assert result == text

    def test_truncate_long_string(self) -> None:
        """Test that long strings are truncated."""
        text = "This is a very long string that needs to be truncated"
        result = truncate_string(text, max_length=20)
        assert len(result) == 20
        assert result.endswith("...")

    def test_truncate_custom_suffix(self) -> None:
        """Test truncation with custom suffix."""
        text = "This is a long string"
        result = truncate_string(text, max_length=15, suffix=">>")
        assert len(result) == 15
        assert result.endswith(">>")

    def test_truncate_exact_length(self) -> None:
        """Test string exactly at max length."""
        text = "Exact"
        result = truncate_string(text, max_length=5)
        assert result == text
