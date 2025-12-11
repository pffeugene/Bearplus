"""Main application module."""

from typing import Optional

from .utils import format_message, validate_name


def greet(name: str, title: Optional[str] = None) -> str:
    """
    Generate a greeting message for the given name.

    Args:
        name: The name to greet
        title: Optional title to include in the greeting

    Returns:
        A formatted greeting message

    Raises:
        ValueError: If the name is invalid
    """
    validate_name(name)

    if title:
        full_name = f"{title} {name}"
    else:
        full_name = name

    return format_message(f"Hello, {full_name}!")


def main() -> None:
    """Main entry point for the application."""
    print(greet("World"))
    print(greet("Smith", title="Dr."))


if __name__ == "__main__":
    main()
