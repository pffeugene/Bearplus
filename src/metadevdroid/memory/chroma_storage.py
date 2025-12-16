"""ChromaDB storage for embeddings and failure signatures."""

import logging
from typing import Dict, List, Optional, Any, Tuple
import json


logger = logging.getLogger(__name__)


class ChromaStorage:
    """ChromaDB-based storage for embeddings and failure signatures."""
    
    def __init__(self, collection_name: str = "qa_embeddings", persist_directory: str = "./chroma_db"):
        """Initialize Chroma storage.
        
        Args:
            collection_name: Name of the Chroma collection
            persist_directory: Directory to persist Chroma data
        """
        self.collection_name = collection_name
        self.persist_directory = persist_directory
        self.collection = None
        self._init_client()
    
    def _init_client(self) -> None:
        """Initialize ChromaDB client and collection."""
        try:
            import chromadb
            from chromadb.config import Settings
            
            # Initialize persistent client
            self.client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(
                    anonymized_telemetry=False,
                    allow_reset=True,
                )
            )
            
            # Get or create collection
            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={"description": "QA failure signatures and test embeddings"}
            )
            
            logger.info(f"ChromaDB collection '{self.collection_name}' initialized")
            
        except ImportError:
            logger.error("ChromaDB not installed. Run: pip install chromadb")
            raise
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            raise
    
    def add_failure_signature(
        self,
        failure_id: str,
        signature_text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Add a failure signature to the collection.
        
        Args:
            failure_id: Unique failure identifier
            signature_text: Text representation of the failure signature
            metadata: Additional metadata about the failure
            
        Returns:
            True if added successfully
        """
        try:
            if not self.collection:
                logger.error("ChromaDB collection not initialized")
                return False
            
            # Prepare metadata
            doc_metadata = metadata or {}
            doc_metadata.update({
                "failure_id": failure_id,
                "timestamp": doc_metadata.get("timestamp", ""),
                "test_type": doc_metadata.get("test_type", ""),
                "module_path": doc_metadata.get("module_path", ""),
                "error_type": doc_metadata.get("error_type", ""),
            })
            
            # Add document to collection
            self.collection.add(
                documents=[signature_text],
                metadatas=[doc_metadata],
                ids=[failure_id]
            )
            
            logger.info(f"Added failure signature: {failure_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding failure signature {failure_id}: {e}")
            return False
    
    def search_similar_failures(
        self,
        query_text: str,
        n_results: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Search for similar failure signatures.
        
        Args:
            query_text: Query text to search for
            n_results: Number of results to return
            filter_metadata: Optional metadata filters
            
        Returns:
            List of similar failures with similarity scores
        """
        try:
            if not self.collection:
                logger.error("ChromaDB collection not initialized")
                return []
            
            # Prepare where clause for filtering
            where_clause = None
            if filter_metadata:
                where_clause = {}
                for key, value in filter_metadata.items():
                    where_clause[key] = {"$eq": value}
            
            # Perform similarity search
            results = self.collection.query(
                query_texts=[query_text],
                n_results=n_results,
                where=where_clause,
            )
            
            # Format results
            formatted_results = []
            if results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    formatted_results.append({
                        'document': doc,
                        'metadata': results['metadatas'][0][i] if results['metadatas'] else None,
                        'distance': results['distances'][0][i] if results['distances'] else None,
                        'id': results['ids'][0][i] if results['ids'] else None,
                    })
            
            logger.info(f"Found {len(formatted_results)} similar failures for query")
            return formatted_results
            
        except Exception as e:
            logger.error(f"Error searching similar failures: {e}")
            return []
    
    def get_failure_patterns(
        self,
        module_path: Optional[str] = None,
        test_type: Optional[str] = None,
        error_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Get failure patterns filtered by metadata.
        
        Args:
            module_path: Filter by module path
            test_type: Filter by test type
            error_type: Filter by error type
            limit: Maximum number of patterns to return
            
        Returns:
            List of failure patterns
        """
        try:
            if not self.collection:
                logger.error("ChromaDB collection not initialized")
                return []
            
            # Build where clause
            where_clause = {}
            if module_path:
                where_clause["module_path"] = {"$eq": module_path}
            if test_type:
                where_clause["test_type"] = {"$eq": test_type}
            if error_type:
                where_clause["error_type"] = {"$eq": error_type}
            
            where_clause = where_clause if where_clause else None
            
            # Get all documents with optional filtering
            results = self.collection.get(
                where=where_clause,
                limit=limit,
            )
            
            # Format results
            formatted_results = []
            if results['documents']:
                for i, doc in enumerate(results['documents']):
                    formatted_results.append({
                        'document': doc,
                        'metadata': results['metadatas'][i] if results['metadatas'] else None,
                        'id': results['ids'][i] if results['ids'] else None,
                    })
            
            logger.info(f"Retrieved {len(formatted_results)} failure patterns")
            return formatted_results
            
        except Exception as e:
            logger.error(f"Error getting failure patterns: {e}")
            return []
    
    def add_test_embedding(
        self,
        test_id: str,
        test_code: str,
        module_path: str,
        test_type: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Add test code embedding for similarity search.
        
        Args:
            test_id: Unique test identifier
            test_code: Test code to embed
            module_path: Module path for the test
            test_type: Type of test
            metadata: Additional metadata
            
        Returns:
            True if added successfully
        """
        try:
            if not self.collection:
                logger.error("ChromaDB collection not initialized")
                return False
            
            # Prepare metadata
            doc_metadata = metadata or {}
            doc_metadata.update({
                "test_id": test_id,
                "module_path": module_path,
                "test_type": test_type,
                "entity_type": "test_code",
            })
            
            # Add document to collection
            self.collection.add(
                documents=[test_code],
                metadatas=[doc_metadata],
                ids=[f"test_{test_id}"]
            )
            
            logger.info(f"Added test embedding: {test_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding test embedding {test_id}: {e}")
            return False
    
    def find_similar_tests(
        self,
        test_code_query: str,
        module_path: Optional[str] = None,
        test_type: Optional[str] = None,
        n_results: int = 10,
    ) -> List[Dict[str, Any]]:
        """Find tests with similar code structure or logic.
        
        Args:
            test_code_query: Test code to compare against
            module_path: Optional module path filter
            test_type: Optional test type filter
            n_results: Number of similar tests to return
            
        Returns:
            List of similar tests
        """
        try:
            if not self.collection:
                logger.error("ChromaDB collection not initialized")
                return []
            
            # Build where clause to filter for test code entities
            where_clause = {"entity_type": {"$eq": "test_code"}}
            
            if module_path:
                where_clause["module_path"] = {"$eq": module_path}
            if test_type:
                where_clause["test_type"] = {"$eq": test_type}
            
            # Perform similarity search
            results = self.collection.query(
                query_texts=[test_code_query],
                n_results=n_results,
                where=where_clause,
            )
            
            # Format results
            formatted_results = []
            if results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    formatted_results.append({
                        'document': doc,
                        'metadata': results['metadatas'][0][i] if results['metadatas'] else None,
                        'distance': results['distances'][0][i] if results['distances'] else None,
                        'id': results['ids'][0][i] if results['ids'] else None,
                    })
            
            logger.info(f"Found {len(formatted_results)} similar tests")
            return formatted_results
            
        except Exception as e:
            logger.error(f"Error finding similar tests: {e}")
            return []
    
    def delete_failure_signature(self, failure_id: str) -> bool:
        """Delete a failure signature from the collection.
        
        Args:
            failure_id: Failure identifier to delete
            
        Returns:
            True if deleted successfully
        """
        try:
            if not self.collection:
                logger.error("ChromaDB collection not initialized")
                return False
            
            self.collection.delete(ids=[failure_id])
            logger.info(f"Deleted failure signature: {failure_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting failure signature {failure_id}: {e}")
            return False
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the collection.
        
        Returns:
            Collection statistics
        """
        try:
            if not self.collection:
                logger.error("ChromaDB collection not initialized")
                return {}
            
            # Get collection info
            count = self.collection.count()
            
            # Count by entity type
            test_count = len(self.collection.get(where={"entity_type": {"$eq": "test_code"}})['ids'])
            failure_count = len(self.collection.get(where={"entity_type": {"$ne": "test_code"}})['ids'])
            
            return {
                'total_documents': count,
                'test_embeddings': test_count,
                'failure_signatures': failure_count,
                'collection_name': self.collection_name,
                'persist_directory': self.persist_directory,
            }
            
        except Exception as e:
            logger.error(f"Error getting collection stats: {e}")
            return {}