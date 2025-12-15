"""Configuration tests."""

from app.config import Settings, get_settings


def test_settings_creation():
    """Test creating settings."""
    settings = Settings()
    assert settings.app_name == "Orchestrator Backend"
    assert settings.environment == "development"
    assert settings.debug is True


def test_settings_custom_values():
    """Test settings with custom values."""
    settings = Settings(
        app_name="Custom App",
        environment="production",
        debug=False,
    )
    assert settings.app_name == "Custom App"
    assert settings.environment == "production"
    assert settings.debug is False


def test_get_settings():
    """Test getting cached settings."""
    settings = get_settings()
    assert settings is not None
    assert isinstance(settings, Settings)
