"""Tests for memory components."""

import pytest
from unittest.mock import Mock, AsyncMock, patch

from metadevdroid.memory.vector_store import VectorStore
from metadevdroid.memory.session_cache import SessionCache
from metadevdroid.memory.rag_service import RAGService


class TestVectorStore:
    """Test VectorStore functionality."""
    
    def test_init(self, mock_chroma_client):
        """Test VectorStore initialization."""
        with patch('metadevdroid.memory.vector_store.chromadb.PersistentClient', return_value=mock_chroma_client):
            store = VectorStore("test_collection")
            assert store.collection_name == "test_collection"
    
    def test_add_documents(self, mock_chroma_client):
        """Test adding documents to vector store."""
        mock_collection = mock_chroma_client.get_or_create_collection.return_value
        
        with patch('metadevdroid.memory.vector_store.chromadb.PersistentClient', return_value=mock_chroma_client):
            store = VectorStore("test_collection")
            ids = store.add_documents(["Test document"])
            
            assert len(ids) == 1
            assert ids[0] == "doc_0"
            
            # Verify ChromaDB calls
            mock_collection.add.assert_called_once()
            call_args = mock_collection.add.call_args
            assert call_args[1]['documents'] == ["Test document"]
            assert call_args[1]['ids'] == ["doc_0"]
    
    def test_search(self, mock_chroma_client):
        """Test searching documents."""
        mock_collection = mock_chroma_client.get_or_create_collection.return_value
        
        with patch('metadevdroid.memory.vector_store.chromadb.PersistentClient', return_value=mock_chroma_client):
            store = VectorStore("test_collection")
            results = store.search("test query")
            
            assert 'documents' in results
            mock_collection.query.assert_called_once()
    
    def test_get_collection_stats(self, mock_chroma_client):
        """Test getting collection statistics."""
        mock_collection = mock_chroma_client.get_or_create_collection.return_value
        mock_collection.count.return_value = 42
        
        with patch('metadevdroid.memory.vector_store.chromadb.PersistentClient', return_value=mock_chroma_client):
            store = VectorStore("test_collection")
            stats = store.get_collection_stats()
            
            assert stats['name'] == "test_collection"
            assert stats['document_count'] == 42


class TestSessionCache:
    """Test SessionCache functionality."""
    
    @pytest.mark.asyncio
    async def test_init(self):
        """Test SessionCache initialization."""
        cache = SessionCache()
        assert cache.redis_url is not None
    
    @pytest.mark.asyncio
    async def test_get_set(self, mock_redis_client):
        """Test getting and setting cache values."""
        with patch('metadevdroid.memory.session_cache.redis.Redis', return_value=mock_redis_client):
            cache = SessionCache()
            
            # Test set
            result = await cache.set("test_key", {"data": "value"})
            assert result is True
            
            # Test get
            mock_redis_client.get.return_value = '{"data": "value"}'
            value = await cache.get("test_key")
            assert value == {"data": "value"}
    
    @pytest.mark.asyncio
    async def test_exists_delete(self, mock_redis_client):
        """Test exists and delete operations."""
        with patch('metadevdroid.memory.session_cache.redis.Redis', return_value=mock_redis_client):
            cache = SessionCache()
            
            # Test exists
            mock_redis_client.exists.return_value = 1
            exists = await cache.exists("test_key")
            assert exists is True
            
            # Test delete
            mock_redis_client.delete.return_value = 1
            deleted = await cache.delete("test_key")
            assert deleted is True
    
    @pytest.mark.asyncio
    async def test_session_operations(self, mock_redis_client):
        """Test session-specific operations."""
        with patch('metadevdroid.memory.session_cache.redis.Redis', return_value=mock_redis_client):
            cache = SessionCache()
            
            # Mock session data
            mock_redis_client.keys.return_value = ["session:test:chat_history"]
            mock_redis_client.get.return_value = '[]'
            
            session_data = await cache.get_session_data("test")
            assert isinstance(session_data, dict)
            
            # Test setting session data
            result = await cache.set_session_data("test", {"chat_history": []})
            assert result is True


class TestRAGService:
    """Test RAGService functionality."""
    
    def test_init(self, mock_chroma_client, mock_ollama_client):
        """Test RAGService initialization."""
        with patch('metadevdroid.memory.rag_service.chromadb.PersistentClient', return_value=mock_chroma_client):
            with patch('metadevdroid.memory.rag_service.OllamaEmbeddings', return_value=mock_ollama_client):
                service = RAGService("test_rag")
                assert service.collection_name == "test_rag"
    
    def test_add_documents(self, mock_chroma_client, mock_ollama_client):
        """Test adding documents to RAG service."""
        mock_collection = mock_chroma_client.get_or_create_collection.return_value
        
        with patch('metadevdroid.memory.rag_service.chromadb.PersistentClient', return_value=mock_chroma_client):
            with patch('metadevdroid.memory.rag_service.OllamaEmbeddings', return_value=mock_ollama_client):
                with patch('metadevdroid.memory.rag_service.RecursiveCharacterTextSplitter') as mock_splitter:
                    mock_splitter.return_value.split_text.return_value = ["chunk1", "chunk2"]
                    
                    service = RAGService("test_rag")
                    ids = service.add_documents(["Test document with multiple chunks"])
                    
                    # Should split into chunks
                    assert len(ids) == 2
                    assert all(id_.startswith("doc_0_chunk_") for id_ in ids)
    
    def test_search(self, mock_chroma_client, mock_ollama_client):
        """Test RAG search functionality."""
        mock_collection = mock_chroma_client.get_or_create_collection.return_value
        
        with patch('metadevdroid.memory.rag_service.chromadb.PersistentClient', return_value=mock_chroma_client):
            with patch('metadevdroid.memory.rag_service.OllamaEmbeddings', return_value=mock_ollama_client):
                service = RAGService("test_rag")
                docs = service.search("test query")
                
                # Should call Chroma similarity search
                mock_collection.query.assert_called_once()
    
    def test_get_relevant_context(self, mock_chroma_client, mock_ollama_client):
        """Test getting relevant context."""
        mock_collection = mock_chroma_client.get_or_create_collection.return_value
        
        with patch('metadevdroid.memory.rag_service.chromadb.PersistentClient', return_value=mock_chroma_client):
            with patch('metadevdroid.memory.rag_service.OllamaEmbeddings', return_value=mock_ollama_client):
                service = RAGService("test_rag")
                context = service.get_relevant_context("test query")
                
                assert isinstance(context, str)
    
    def test_collection_stats(self, mock_chroma_client, mock_ollama_client):
        """Test getting RAG collection statistics."""
        mock_collection = mock_chroma_client.get_or_create_collection.return_value
        mock_collection.count.return_value = 100
        
        with patch('metadevdroid.memory.rag_service.chromadb.PersistentClient', return_value=mock_chroma_client):
            with patch('metadevdroid.memory.rag_service.OllamaEmbeddings', return_value=mock_ollama_client):
                service = RAGService("test_rag")
                stats = service.get_collection_stats()
                
                assert stats['collection_name'] == "test_rag"
                assert stats['document_count'] == 100
                assert 'embeddings_model' in stats