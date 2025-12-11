"""Test that package imports work correctly."""


def test_metadevdroid_import() -> None:
    """Test that metadevdroid package can be imported."""
    import metadevdroid

    assert hasattr(metadevdroid, "__version__")
    assert metadevdroid.__version__ == "0.1.0"


def test_config_import() -> None:
    """Test that config module can be imported."""
    from metadevdroid import get_settings

    settings = get_settings()
    assert settings is not None
    assert settings.app_name == "MetaDevDroid"


def test_submodules_import() -> None:
    """Test that all submodules can be imported."""
    from metadevdroid import agents, api, core, memory, ui

    assert api is not None
    assert agents is not None
    assert core is not None
    assert memory is not None
    assert ui is not None


def test_fastapi_app_creation() -> None:
    """Test that FastAPI app can be created."""
    from metadevdroid.api.app import create_app

    app = create_app()
    assert app is not None
    assert app.title == "MetaDevDroid"
