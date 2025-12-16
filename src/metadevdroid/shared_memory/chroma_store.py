"""Chroma store for vector embeddings and semantic search."""

from typing import Any, Dict, List, Optional
import uuid

try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False


class ChromaStore:
    """Chroma-based store for embeddings and semantic search."""
    
    def __init__(
        self,
        persist_directory: str = "data/chroma",
        collection_name: str = "market_insights",
    ):
        """Initialize Chroma store.
        
        Args:
            persist_directory: Directory to persist Chroma data
            collection_name: Name of the collection to use
        """
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        
        if not CHROMADB_AVAILABLE:
            self.client = None
            self.collection = None
            return
        
        try:
            self.client = chromadb.Client(Settings(
                persist_directory=persist_directory,
                anonymized_telemetry=False,
            ))
            self.collection = self.client.get_or_create_collection(
                name=collection_name,
                metadata={"description": "Market analysis insights and embeddings"}
            )
        except Exception as e:
            print(f"Error initializing Chroma: {e}")
            self.client = None
            self.collection = None
    
    def store_insight(
        self,
        text: str,
        metadata: Dict[str, Any],
        insight_id: Optional[str] = None,
    ) -> str:
        """Store an insight with embeddings.
        
        Args:
            text: Text content to embed and store
            metadata: Metadata associated with the insight
            insight_id: Optional custom ID (will be generated if not provided)
            
        Returns:
            ID of the stored insight
        """
        if self.collection is None:
            # Mock mode for testing
            return insight_id or str(uuid.uuid4())
        
        try:
            insight_id = insight_id or str(uuid.uuid4())
            
            self.collection.add(
                documents=[text],
                metadatas=[metadata],
                ids=[insight_id]
            )
            
            return insight_id
        except Exception as e:
            print(f"Error storing insight: {e}")
            return insight_id or str(uuid.uuid4())
    
    def search_insights(
        self,
        query: str,
        n_results: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Search for similar insights.
        
        Args:
            query: Search query text
            n_results: Number of results to return
            filter_metadata: Optional metadata filters
            
        Returns:
            List of matching insights with scores
        """
        if self.collection is None:
            # Mock mode for testing
            return [
                {
                    "id": f"mock_insight_{i}",
                    "text": f"Mock insight {i} matching: {query[:50]}",
                    "metadata": {"source": "mock"},
                    "score": 0.9 - (i * 0.1),
                }
                for i in range(min(n_results, 3))
            ]
        
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results,
                where=filter_metadata,
            )
            
            insights = []
            if results and results["documents"]:
                for i, doc in enumerate(results["documents"][0]):
                    insights.append({
                        "id": results["ids"][0][i],
                        "text": doc,
                        "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                        "score": results["distances"][0][i] if results.get("distances") else 0.0,
                    })
            
            return insights
        except Exception as e:
            print(f"Error searching insights: {e}")
            return []
    
    def get_insight(self, insight_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a specific insight by ID.
        
        Args:
            insight_id: ID of the insight to retrieve
            
        Returns:
            Insight data or None if not found
        """
        if self.collection is None:
            return None
        
        try:
            results = self.collection.get(ids=[insight_id])
            
            if results and results["documents"]:
                return {
                    "id": results["ids"][0],
                    "text": results["documents"][0],
                    "metadata": results["metadatas"][0] if results["metadatas"] else {},
                }
            
            return None
        except Exception as e:
            print(f"Error retrieving insight: {e}")
            return None
    
    def delete_insight(self, insight_id: str) -> bool:
        """Delete an insight by ID.
        
        Args:
            insight_id: ID of the insight to delete
            
        Returns:
            True if successful, False otherwise
        """
        if self.collection is None:
            return True
        
        try:
            self.collection.delete(ids=[insight_id])
            return True
        except Exception as e:
            print(f"Error deleting insight: {e}")
            return False
