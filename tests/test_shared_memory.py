"""Shared memory tests."""

from app.shared_memory.memory import SharedMemory


def test_set_and_get():
    """Test setting and getting values."""
    memory = SharedMemory()
    memory.set("key1", "value1")
    assert memory.get("key1") == "value1"


def test_get_default():
    """Test getting with default value."""
    memory = SharedMemory()
    assert memory.get("nonexistent", "default") == "default"


def test_delete():
    """Test deleting values."""
    memory = SharedMemory()
    memory.set("key1", "value1")
    deleted = memory.delete("key1")
    assert deleted is True
    assert memory.get("key1") is None


def test_delete_nonexistent():
    """Test deleting nonexistent key."""
    memory = SharedMemory()
    deleted = memory.delete("nonexistent")
    assert deleted is False


def test_clear():
    """Test clearing memory."""
    memory = SharedMemory()
    memory.set("key1", "value1")
    memory.set("key2", "value2")
    memory.clear()
    assert memory.get_all() == {}


def test_update():
    """Test updating multiple values."""
    memory = SharedMemory()
    memory.update({"key1": "value1", "key2": "value2"})
    assert memory.get("key1") == "value1"
    assert memory.get("key2") == "value2"


def test_get_all():
    """Test getting all data."""
    memory = SharedMemory()
    memory.set("key1", "value1")
    memory.set("key2", "value2")
    all_data = memory.get_all()
    assert len(all_data) == 2
    assert all_data["key1"] == "value1"
