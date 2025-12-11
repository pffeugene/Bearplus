import pytest
import sys
from unittest.mock import Mock, MagicMock, patch
from metadevdroid.memory.backends.vector_store import VectorStore


def test_vector_store_disabled():
    """Test vector store with disabled flag."""
    store = VectorStore(
        persist_directory="./test_chroma",
        collection_name="test",
        enabled=False
    )
    
    assert store.is_available() is False
    assert store.upsert_embedding("id", "text") is False
    assert store.query("query") == []
    assert store.delete("id") is False


def test_vector_store_initialization_failure():
    """Test graceful fallback when ChromaDB initialization fails."""
    mock_chromadb = MagicMock()
    mock_chromadb.PersistentClient.side_effect = Exception("Connection failed")
    
    with patch.dict('sys.modules', {'chromadb': mock_chromadb}):
        store = VectorStore(
            persist_directory="./test_chroma",
            collection_name="test",
            enabled=True
        )
        
        assert store.is_available() is False


def test_vector_store_upsert_embedding():
    """Test upserting embeddings."""
    mock_chromadb = MagicMock()
    mock_client = Mock()
    mock_collection = Mock()
    mock_chromadb.PersistentClient.return_value = mock_client
    mock_client.get_or_create_collection.return_value = mock_collection
    
    with patch.dict('sys.modules', {'chromadb': mock_chromadb}):
        store = VectorStore(
            persist_directory="./test_chroma",
            collection_name="test",
            enabled=True
        )
        
        result = store.upsert_embedding(
            entity_id="test_id",
            text="test text",
            metadata={"type": "test"}
        )
        
        assert result is True
        mock_collection.upsert.assert_called_once()


def test_vector_store_query():
    """Test querying embeddings."""
    mock_chromadb = MagicMock()
    mock_client = Mock()
    mock_collection = Mock()
    mock_chromadb.PersistentClient.return_value = mock_client
    mock_client.get_or_create_collection.return_value = mock_collection
    
    mock_collection.query.return_value = {
        'ids': [['id1', 'id2']],
        'documents': [['doc1', 'doc2']],
        'metadatas': [[{'type': 'test1'}, {'type': 'test2'}]],
        'distances': [[0.1, 0.2]]
    }
    
    with patch.dict('sys.modules', {'chromadb': mock_chromadb}):
        store = VectorStore(
            persist_directory="./test_chroma",
            collection_name="test",
            enabled=True
        )
        
        results = store.query("test query", n_results=2)
        
        assert len(results) == 2
        assert results[0]['id'] == 'id1'
        assert results[0]['text'] == 'doc1'
        assert results[0]['distance'] == 0.1


def test_vector_store_delete():
    """Test deleting embeddings."""
    mock_chromadb = MagicMock()
    mock_client = Mock()
    mock_collection = Mock()
    mock_chromadb.PersistentClient.return_value = mock_client
    mock_client.get_or_create_collection.return_value = mock_collection
    
    with patch.dict('sys.modules', {'chromadb': mock_chromadb}):
        store = VectorStore(
            persist_directory="./test_chroma",
            collection_name="test",
            enabled=True
        )
        
        result = store.delete("test_id")
        
        assert result is True
        mock_collection.delete.assert_called_once_with(ids=["test_id"])


def test_vector_store_upsert_error_handling():
    """Test error handling during upsert."""
    mock_chromadb = MagicMock()
    mock_client = Mock()
    mock_collection = Mock()
    mock_chromadb.PersistentClient.return_value = mock_client
    mock_client.get_or_create_collection.return_value = mock_collection
    
    mock_collection.upsert.side_effect = Exception("Upsert failed")
    
    with patch.dict('sys.modules', {'chromadb': mock_chromadb}):
        store = VectorStore(
            persist_directory="./test_chroma",
            collection_name="test",
            enabled=True
        )
        
        result = store.upsert_embedding("test_id", "test text")
        
        assert result is False
