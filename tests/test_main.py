"""Tests for the main module."""

import pytest

from src.app.main import greet


class TestGreet:
    """Tests for the greet function."""

    def test_greet_simple_name(self) -> None:
        """Test greeting with a simple name."""
        result = greet("Alice")
        assert "Hello, Alice!" in result

    def test_greet_with_title(self) -> None:
        """Test greeting with a title."""
        result = greet("Johnson", title="Mr.")
        assert "Hello, Mr. Johnson!" in result

    def test_greet_empty_name_raises_error(self) -> None:
        """Test that empty name raises ValueError."""
        with pytest.raises(ValueError, match="Name cannot be empty"):
            greet("")

    def test_greet_whitespace_name_raises_error(self) -> None:
        """Test that whitespace-only name raises ValueError."""
        with pytest.raises(ValueError, match="Name cannot be empty"):
            greet("   ")

    def test_greet_invalid_characters_raises_error(self) -> None:
        """Test that name with invalid characters raises ValueError."""
        with pytest.raises(ValueError, match="Name contains invalid characters"):
            greet("Alice123")

    def test_greet_with_hyphenated_name(self) -> None:
        """Test greeting with hyphenated name."""
        result = greet("Mary-Jane")
        assert "Hello, Mary-Jane!" in result

    def test_greet_with_apostrophe(self) -> None:
        """Test greeting with name containing apostrophe."""
        result = greet("O'Brien")
        assert "Hello, O'Brien!" in result
