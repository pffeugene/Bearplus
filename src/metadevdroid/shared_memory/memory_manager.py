"""Unified memory manager for coordinating all storage backends."""

from typing import Any, Dict, List, Optional

from metadevdroid.shared_memory.sqlite_store import SQLiteStore
from metadevdroid.shared_memory.chroma_store import ChromaStore
from metadevdroid.shared_memory.redis_store import RedisStore


class SharedMemoryManager:
    """Unified manager for all shared memory stores.
    
    Coordinates SQLite, Chroma, and Redis stores to provide a single
    interface for storing and retrieving agent outputs.
    """
    
    def __init__(
        self,
        sqlite_path: str = "data/metadevdroid.db",
        chroma_path: str = "data/chroma",
        redis_host: str = "localhost",
        redis_port: int = 6379,
    ):
        """Initialize shared memory manager.
        
        Args:
            sqlite_path: Path to SQLite database
            chroma_path: Path to Chroma data directory
            redis_host: Redis host
            redis_port: Redis port
        """
        self.sqlite = SQLiteStore(db_path=sqlite_path)
        self.chroma = ChromaStore(persist_directory=chroma_path)
        self.redis = RedisStore(host=redis_host, port=redis_port)
    
    def store_analysis(
        self,
        analysis_id: str,
        agent_id: str,
        agent_name: str,
        target_domain: str,
        analysis_data: Dict[str, Any],
    ) -> bool:
        """Store a complete analysis across all backends.
        
        Stores:
        - Structured report in SQLite
        - Key insights as embeddings in Chroma
        - Quick lookup cache in Redis
        
        Args:
            analysis_id: Unique analysis identifier
            agent_id: Agent that generated the analysis
            agent_name: Name of the agent
            target_domain: Domain that was analyzed
            analysis_data: Complete analysis data
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Store in SQLite
            sqlite_success = self.sqlite.store_report(
                analysis_id=analysis_id,
                agent_id=agent_id,
                agent_name=agent_name,
                target_domain=target_domain,
                report_type="market_analysis",
                report_data=analysis_data,
            )
            
            # Store key insights in Chroma
            if "market_trends" in analysis_data:
                trends = analysis_data["market_trends"]
                if "summary" in trends:
                    self.chroma.store_insight(
                        text=trends["summary"],
                        metadata={
                            "analysis_id": analysis_id,
                            "type": "market_trends",
                            "domain": target_domain,
                        },
                        insight_id=f"{analysis_id}_trends",
                    )
            
            if "competitor_analysis" in analysis_data:
                competitors = analysis_data["competitor_analysis"]
                if "summary" in competitors:
                    self.chroma.store_insight(
                        text=competitors["summary"],
                        metadata={
                            "analysis_id": analysis_id,
                            "type": "competitor_analysis",
                            "domain": target_domain,
                        },
                        insight_id=f"{analysis_id}_competitors",
                    )
            
            if "niche_opportunities" in analysis_data:
                niches = analysis_data["niche_opportunities"]
                if "summary" in niches:
                    self.chroma.store_insight(
                        text=niches["summary"],
                        metadata={
                            "analysis_id": analysis_id,
                            "type": "niche_opportunities",
                            "domain": target_domain,
                        },
                        insight_id=f"{analysis_id}_niches",
                    )
            
            # Cache in Redis for quick lookup
            redis_success = self.redis.cache_analysis(analysis_id, analysis_data)
            
            return sqlite_success and redis_success
        except Exception as e:
            print(f"Error storing analysis: {e}")
            return False
    
    def get_analysis(self, analysis_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve an analysis by ID.
        
        Checks Redis cache first, then falls back to SQLite.
        
        Args:
            analysis_id: Analysis identifier
            
        Returns:
            Analysis data or None if not found
        """
        # Try Redis cache first
        cached = self.redis.get_cached_analysis(analysis_id)
        if cached:
            return cached
        
        # Fall back to SQLite
        report = self.sqlite.get_report(analysis_id)
        if report:
            analysis_data = report["report_data"]
            # Re-cache in Redis
            self.redis.cache_analysis(analysis_id, analysis_data)
            return analysis_data
        
        return None
    
    def search_similar_insights(
        self,
        query: str,
        n_results: int = 5,
    ) -> List[Dict[str, Any]]:
        """Search for similar insights using semantic search.
        
        Args:
            query: Search query
            n_results: Number of results to return
            
        Returns:
            List of similar insights
        """
        return self.chroma.search_insights(query, n_results=n_results)
    
    def list_analyses(
        self,
        target_domain: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """List available analyses.
        
        Args:
            target_domain: Filter by target domain
            limit: Maximum number of results
            
        Returns:
            List of analysis summaries
        """
        return self.sqlite.list_reports(
            target_domain=target_domain,
            report_type="market_analysis",
            limit=limit,
        )
