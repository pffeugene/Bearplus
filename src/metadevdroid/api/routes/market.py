"""Market analyst agent API routes."""

from typing import Dict, Any
from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime

from metadevdroid.api.models.market import (
    MarketAnalysisRequest,
    MarketAnalysisResponse,
    AnalysisMetadata,
    MarketTrendsData,
    CompetitorAnalysisData,
    CompetitorData,
    NicheOpportunitiesData,
    NicheData,
    SharedMemoryArtifacts,
)
from metadevdroid.agents.market import MarketAnalystAgent
from metadevdroid.orchestrator.graph import AgentOrchestrator
from metadevdroid.shared_memory.memory_manager import SharedMemoryManager


router = APIRouter(prefix="/agents/market", tags=["market"])

# Global instances (in production, use dependency injection)
_orchestrator = None
_memory_manager = None


def get_orchestrator() -> AgentOrchestrator:
    """Get or create orchestrator instance."""
    global _orchestrator, _memory_manager
    
    if _orchestrator is None:
        _memory_manager = SharedMemoryManager()
        _orchestrator = AgentOrchestrator(memory_manager=_memory_manager)
        
        # Register market analyst agent
        market_agent = MarketAnalystAgent()
        _orchestrator.register_agent(market_agent, "market_analyst")
    
    return _orchestrator


def get_memory_manager() -> SharedMemoryManager:
    """Get or create memory manager instance."""
    global _memory_manager
    
    if _memory_manager is None:
        _memory_manager = SharedMemoryManager()
    
    return _memory_manager


@router.post("/analyze", response_model=MarketAnalysisResponse)
async def analyze_market(
    request: MarketAnalysisRequest,
    orchestrator: AgentOrchestrator = Depends(get_orchestrator),
) -> MarketAnalysisResponse:
    """Execute market analysis.
    
    Analyzes the target domain using the Market Analyst agent, which can include:
    - Market trend analysis
    - Competitor analysis
    - Niche opportunity discovery
    
    Results are stored in shared memory (SQLite, Chroma, Redis) for later retrieval.
    
    Args:
        request: Market analysis request with target domain and parameters
        orchestrator: Agent orchestrator (injected)
        
    Returns:
        Market analysis results with references to shared memory artifacts
        
    Raises:
        HTTPException: If analysis fails
    """
    try:
        # Convert request to agent input format
        inputs = {
            "target_domain": request.target_domain,
            "competitors": request.competitors,
            "analysis_depth": request.analysis_depth,
            "include_trends": request.include_trends,
            "include_competitors": request.include_competitors,
            "include_niches": request.include_niches,
        }
        
        # Execute agent directly
        results = await orchestrator.execute_agent("market_analyst", inputs)
        
        if results.get("status") == "error":
            raise HTTPException(
                status_code=500,
                detail=f"Analysis failed: {results.get('error', 'Unknown error')}"
            )
        
        # Convert results to response model
        response_data = _convert_to_response(results)
        
        return MarketAnalysisResponse(**response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@router.get("/analyze/{analysis_id}", response_model=MarketAnalysisResponse)
async def get_analysis(
    analysis_id: str,
    memory_manager: SharedMemoryManager = Depends(get_memory_manager),
) -> MarketAnalysisResponse:
    """Retrieve a previous analysis by ID.
    
    Args:
        analysis_id: Unique analysis identifier
        memory_manager: Shared memory manager (injected)
        
    Returns:
        Market analysis results
        
    Raises:
        HTTPException: If analysis not found
    """
    try:
        results = memory_manager.get_analysis(analysis_id)
        
        if not results:
            raise HTTPException(
                status_code=404,
                detail=f"Analysis '{analysis_id}' not found"
            )
        
        response_data = _convert_to_response(results)
        return MarketAnalysisResponse(**response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve analysis: {str(e)}")


@router.get("/search")
async def search_insights(
    query: str,
    limit: int = 5,
    memory_manager: SharedMemoryManager = Depends(get_memory_manager),
) -> Dict[str, Any]:
    """Search for similar insights using semantic search.
    
    Args:
        query: Search query
        limit: Maximum number of results
        memory_manager: Shared memory manager (injected)
        
    Returns:
        List of similar insights
    """
    try:
        insights = memory_manager.search_similar_insights(query, n_results=limit)
        
        return {
            "query": query,
            "results": insights,
            "count": len(insights),
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@router.get("/list")
async def list_analyses(
    target_domain: str = None,
    limit: int = 100,
    memory_manager: SharedMemoryManager = Depends(get_memory_manager),
) -> Dict[str, Any]:
    """List available analyses.
    
    Args:
        target_domain: Optional filter by target domain
        limit: Maximum number of results
        memory_manager: Shared memory manager (injected)
        
    Returns:
        List of analysis summaries
    """
    try:
        analyses = memory_manager.list_analyses(
            target_domain=target_domain,
            limit=limit,
        )
        
        return {
            "analyses": analyses,
            "count": len(analyses),
            "filters": {
                "target_domain": target_domain,
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list analyses: {str(e)}")


def _convert_to_response(results: Dict[str, Any]) -> Dict[str, Any]:
    """Convert agent results to API response format.
    
    Args:
        results: Raw agent results
        
    Returns:
        Dictionary formatted for MarketAnalysisResponse
    """
    response = {
        "status": results.get("status", "unknown"),
        "analysis_id": results.get("analysis_id", "unknown"),
        "target_domain": results.get("target_domain", "unknown"),
        "timestamp": results.get("timestamp", datetime.utcnow().isoformat()),
        "metadata": AnalysisMetadata(
            agent_id=results.get("metadata", {}).get("agent_id", "unknown"),
            agent_name=results.get("metadata", {}).get("agent_name", "unknown"),
            analysis_depth=results.get("metadata", {}).get("analysis_depth", "detailed"),
        ),
        "shared_memory": SharedMemoryArtifacts(
            sqlite_report_id=results.get("analysis_id"),
            redis_cache_key=f"analysis:{results.get('analysis_id')}" if results.get("analysis_id") else None,
            chroma_insight_ids=[
                f"{results.get('analysis_id')}_trends",
                f"{results.get('analysis_id')}_competitors",
                f"{results.get('analysis_id')}_niches",
            ] if results.get("analysis_id") else None,
        ),
    }
    
    # Add market trends if present
    if "market_trends" in results:
        trends = results["market_trends"]
        response["market_trends"] = MarketTrendsData(
            summary=trends.get("summary", ""),
            market_size=trends.get("market_size"),
            growth_rate=trends.get("growth_rate"),
            key_trends=trends.get("key_trends"),
            opportunities=trends.get("opportunities"),
            threats=trends.get("threats"),
            depth=trends.get("depth", "detailed"),
        )
    
    # Add competitor analysis if present
    if "competitor_analysis" in results:
        comp_data = results["competitor_analysis"]
        
        # Convert competitor data
        competitors = []
        if "competitors" in comp_data and comp_data["competitors"]:
            for comp in comp_data["competitors"]:
                competitors.append(CompetitorData(
                    name=comp.get("name", "Unknown"),
                    market_position=comp.get("market_position", "Unknown"),
                    strengths=comp.get("strengths", []),
                    weaknesses=comp.get("weaknesses", []),
                    value_proposition=comp.get("value_proposition", ""),
                ))
        
        response["competitor_analysis"] = CompetitorAnalysisData(
            summary=comp_data.get("summary", ""),
            competitors=competitors if competitors else None,
            key_insights=comp_data.get("key_insights"),
            depth=comp_data.get("depth", "detailed"),
        )
    
    # Add niche opportunities if present
    if "niche_opportunities" in results:
        niche_data = results["niche_opportunities"]
        
        # Convert niche data
        niches = []
        if "niches" in niche_data and niche_data["niches"]:
            for niche in niche_data["niches"]:
                niches.append(NicheData(
                    name=niche.get("name", "Unknown"),
                    description=niche.get("description", ""),
                    opportunity_score=niche.get("opportunity_score", 0.0),
                    rationale=niche.get("rationale", ""),
                ))
        
        response["niche_opportunities"] = NicheOpportunitiesData(
            summary=niche_data.get("summary", ""),
            niches=niches if niches else None,
            depth=niche_data.get("depth", "detailed"),
        )
    
    return response
