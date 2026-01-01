"""Vector store implementation using ChromaDB."""

from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings

from metadevdroid.core.logging import get_logger
from metadevdroid.core.config import get_config as get_settings

logger = get_logger(__name__)


class VectorStore:
    """ChromaDB-based vector store for semantic search and RAG."""

    def __init__(self, collection_name: str = "metadevdroid") -> None:
        """Initialize vector store with ChromaDB.
        
        Args:
            collection_name: Name of the collection to use
        """
        self.collection_name = collection_name
        self.settings = get_settings()
        
        # Initialize ChromaDB client
        self.client = chromadb.PersistentClient(
            path=self.settings.chroma_persist_dir
        )
        
        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        
        logger.info(f"VectorStore initialized with collection: {collection_name}")

    def add_documents(
        self,
        documents: List[str],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None
    ) -> List[str]:
        """Add documents to the vector store.
        
        Args:
            documents: List of document texts
            metadatas: Optional list of metadata dictionaries
            ids: Optional list of document IDs
            
        Returns:
            List of document IDs
        """
        if ids is None:
            ids = [f"doc_{i}" for i in range(len(documents))]
            
        self.collection.add(
            documents=documents,
            metadatas=metadatas or [{} for _ in documents],
            ids=ids
        )
        
        logger.info(f"Added {len(documents)} documents to collection")
        return ids

    def search(
        self,
        query: str,
        n_results: int = 5,
        where: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Search for similar documents.
        
        Args:
            query: Query text
            n_results: Number of results to return
            where: Optional filter conditions
            
        Returns:
            Search results with documents, distances, and metadata
        """
        results = self.collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where
        )
        
        logger.debug(f"Search for '{query}' returned {len(results['documents'][0])} results")
        return results

    def get_document(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific document by ID.
        
        Args:
            doc_id: Document ID
            
        Returns:
            Document data or None if not found
        """
        try:
            result = self.collection.get(ids=[doc_id])
            if result['documents']:
                return {
                    'id': doc_id,
                    'document': result['documents'][0],
                    'metadata': result['metadatas'][0] if result['metadatas'] else {}
                }
        except Exception as e:
            logger.error(f"Error getting document {doc_id}: {e}")
            
        return None

    def delete_document(self, doc_id: str) -> bool:
        """Delete a document from the vector store.
        
        Args:
            doc_id: Document ID to delete
            
        Returns:
            True if deleted, False otherwise
        """
        try:
            self.collection.delete(ids=[doc_id])
            logger.info(f"Deleted document: {doc_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting document {doc_id}: {e}")
            return False

    def update_document(
        self,
        doc_id: str,
        document: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Update a document in the vector store.
        
        Args:
            doc_id: Document ID
            document: New document text (optional)
            metadata: New metadata (optional)
            
        Returns:
            True if updated, False otherwise
        """
        try:
            update_data = {'ids': [doc_id]}
            
            if document is not None:
                update_data['documents'] = [document]
                
            if metadata is not None:
                update_data['metadatas'] = [metadata]
                
            self.collection.update(**update_data)
            logger.info(f"Updated document: {doc_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating document {doc_id}: {e}")
            return False

    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the collection.
        
        Returns:
            Collection statistics
        """
        try:
            count = self.collection.count()
            return {
                'name': self.collection_name,
                'document_count': count,
                'persist_dir': self.settings.chroma_persist_dir
            }
        except Exception as e:
            logger.error(f"Error getting collection stats: {e}")
            return {'name': self.collection_name, 'document_count': 0, 'error': str(e)}