"""Utility functions for the application."""

import re


def validate_name(name: str) -> None:
    """
    Validate that a name is not empty and contains valid characters.

    Args:
        name: The name to validate

    Raises:
        ValueError: If the name is empty or contains invalid characters
    """
    if not name or not name.strip():
        raise ValueError("Name cannot be empty")

    if not re.match(r"^[a-zA-Z\s\-'.]+$", name):
        raise ValueError("Name contains invalid characters")


def format_message(message: str, width: int = 50) -> str:
    """
    Format a message with proper capitalization and optional padding.

    Args:
        message: The message to format
        width: The width to center the message within (default: 50)

    Returns:
        The formatted message
    """
    if not message:
        return ""

    formatted = message.strip()

    if width > len(formatted):
        formatted = formatted.center(width)

    return formatted


def truncate_string(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    Truncate a string to a maximum length, adding a suffix if truncated.

    Args:
        text: The text to truncate
        max_length: Maximum length of the output string
        suffix: Suffix to add when truncating

    Returns:
        The truncated string
    """
    if len(text) <= max_length:
        return text

    return text[: max_length - len(suffix)] + suffix
