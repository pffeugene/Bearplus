from typing import Optional, List, Dict, Any
import logging

logger = logging.getLogger(__name__)


class VectorStore:
    """ChromaDB vector store wrapper with graceful fallback."""
    
    def __init__(
        self,
        persist_directory: str,
        collection_name: str,
        enabled: bool = True
    ):
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.enabled = enabled
        self.client = None
        self.collection = None
        
        if self.enabled:
            try:
                import chromadb
                self.client = chromadb.PersistentClient(path=persist_directory)
                self.collection = self.client.get_or_create_collection(
                    name=collection_name
                )
                logger.info(f"ChromaDB initialized: {collection_name}")
            except Exception as e:
                logger.warning(f"ChromaDB initialization failed: {e}. Continuing without vector store.")
                self.enabled = False
    
    def upsert_embedding(
        self,
        entity_id: str,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        embedding: Optional[List[float]] = None
    ) -> bool:
        """Upsert an embedding into the vector store."""
        if not self.enabled or not self.collection:
            return False
        
        try:
            if embedding:
                self.collection.upsert(
                    ids=[entity_id],
                    documents=[text],
                    metadatas=[metadata or {}],
                    embeddings=[embedding]
                )
            else:
                self.collection.upsert(
                    ids=[entity_id],
                    documents=[text],
                    metadatas=[metadata or {}]
                )
            return True
        except Exception as e:
            logger.error(f"Failed to upsert embedding: {e}")
            return False
    
    def query(
        self,
        query_text: str,
        n_results: int = 10,
        where: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Query similar embeddings."""
        if not self.enabled or not self.collection:
            return []
        
        try:
            results = self.collection.query(
                query_texts=[query_text],
                n_results=n_results,
                where=where
            )
            
            if not results or not results.get('ids'):
                return []
            
            formatted_results = []
            ids = results['ids'][0] if results['ids'] else []
            documents = results['documents'][0] if results['documents'] else []
            metadatas = results['metadatas'][0] if results['metadatas'] else []
            distances = results['distances'][0] if results.get('distances') else []
            
            for i, entity_id in enumerate(ids):
                formatted_results.append({
                    'id': entity_id,
                    'text': documents[i] if i < len(documents) else None,
                    'metadata': metadatas[i] if i < len(metadatas) else {},
                    'distance': distances[i] if i < len(distances) else None
                })
            
            return formatted_results
        except Exception as e:
            logger.error(f"Failed to query embeddings: {e}")
            return []
    
    def delete(self, entity_id: str) -> bool:
        """Delete an embedding."""
        if not self.enabled or not self.collection:
            return False
        
        try:
            self.collection.delete(ids=[entity_id])
            return True
        except Exception as e:
            logger.error(f"Failed to delete embedding: {e}")
            return False
    
    def is_available(self) -> bool:
        """Check if vector store is available."""
        return self.enabled and self.collection is not None
