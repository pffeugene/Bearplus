"""Pydantic models for market analysis API."""

from typing import Any, Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class MarketAnalysisRequest(BaseModel):
    """Request model for market analysis."""
    
    target_domain: str = Field(
        ...,
        description="Target domain or industry to analyze",
        min_length=1,
        examples=["AI SaaS", "E-commerce", "FinTech"]
    )
    
    competitors: List[str] = Field(
        default_factory=list,
        description="List of competitor names to analyze",
        examples=[["OpenAI", "Anthropic", "Google AI"]]
    )
    
    analysis_depth: str = Field(
        default="detailed",
        description="Analysis depth: 'quick' or 'detailed'",
        pattern="^(quick|detailed)$"
    )
    
    include_trends: bool = Field(
        default=True,
        description="Include market trend analysis"
    )
    
    include_competitors: bool = Field(
        default=True,
        description="Include competitor analysis"
    )
    
    include_niches: bool = Field(
        default=True,
        description="Include niche opportunity discovery"
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "target_domain": "AI SaaS",
                "competitors": ["OpenAI", "Anthropic", "Google AI"],
                "analysis_depth": "detailed",
                "include_trends": True,
                "include_competitors": True,
                "include_niches": True
            }
        }
    }


class MarketTrendsData(BaseModel):
    """Market trends analysis data."""
    
    summary: str = Field(..., description="Summary of market trends")
    market_size: Optional[str] = Field(None, description="Current market size")
    growth_rate: Optional[str] = Field(None, description="Market growth rate")
    key_trends: Optional[List[str]] = Field(None, description="Key market trends")
    opportunities: Optional[List[str]] = Field(None, description="Market opportunities")
    threats: Optional[List[str]] = Field(None, description="Market threats")
    depth: str = Field(..., description="Analysis depth")


class CompetitorData(BaseModel):
    """Individual competitor data."""
    
    name: str = Field(..., description="Competitor name")
    market_position: str = Field(..., description="Market position")
    strengths: List[str] = Field(..., description="Key strengths")
    weaknesses: List[str] = Field(..., description="Key weaknesses")
    value_proposition: str = Field(..., description="Value proposition")


class CompetitorAnalysisData(BaseModel):
    """Competitor analysis data."""
    
    summary: str = Field(..., description="Summary of competitor analysis")
    competitors: Optional[List[CompetitorData]] = Field(
        None,
        description="Detailed competitor data"
    )
    key_insights: Optional[List[str]] = Field(None, description="Key competitive insights")
    depth: str = Field(..., description="Analysis depth")


class NicheData(BaseModel):
    """Individual niche opportunity data."""
    
    name: str = Field(..., description="Niche name")
    description: str = Field(..., description="Niche description")
    opportunity_score: float = Field(..., description="Opportunity score (0-10)")
    rationale: str = Field(..., description="Rationale for the opportunity")


class NicheOpportunitiesData(BaseModel):
    """Niche opportunities data."""
    
    summary: str = Field(..., description="Summary of niche opportunities")
    niches: Optional[List[NicheData]] = Field(None, description="Identified niches")
    depth: str = Field(..., description="Analysis depth")


class AnalysisMetadata(BaseModel):
    """Metadata about the analysis."""
    
    agent_id: str = Field(..., description="ID of the agent that performed the analysis")
    agent_name: str = Field(..., description="Name of the agent")
    analysis_depth: str = Field(..., description="Analysis depth")


class SharedMemoryArtifacts(BaseModel):
    """References to shared memory artifacts."""
    
    sqlite_report_id: Optional[str] = Field(
        None,
        description="ID for retrieving the full report from SQLite"
    )
    
    chroma_insight_ids: Optional[List[str]] = Field(
        None,
        description="IDs for retrieving embeddings from Chroma"
    )
    
    redis_cache_key: Optional[str] = Field(
        None,
        description="Redis key for quick lookup"
    )


class MarketAnalysisResponse(BaseModel):
    """Response model for market analysis."""
    
    status: str = Field(..., description="Execution status")
    analysis_id: str = Field(..., description="Unique analysis identifier")
    target_domain: str = Field(..., description="Domain that was analyzed")
    
    market_trends: Optional[MarketTrendsData] = Field(
        None,
        description="Market trends analysis results"
    )
    
    competitor_analysis: Optional[CompetitorAnalysisData] = Field(
        None,
        description="Competitor analysis results"
    )
    
    niche_opportunities: Optional[NicheOpportunitiesData] = Field(
        None,
        description="Niche opportunity discovery results"
    )
    
    timestamp: str = Field(..., description="Analysis timestamp (ISO format)")
    metadata: AnalysisMetadata = Field(..., description="Analysis metadata")
    
    shared_memory: SharedMemoryArtifacts = Field(
        default_factory=SharedMemoryArtifacts,
        description="References to shared memory storage"
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "success",
                "analysis_id": "market_analysis_20231216_120000",
                "target_domain": "AI SaaS",
                "market_trends": {
                    "summary": "The AI SaaS market is experiencing rapid growth...",
                    "market_size": "Growing rapidly",
                    "growth_rate": "15-20% annually",
                    "key_trends": ["Increasing AI adoption", "Cloud migration"],
                    "depth": "detailed"
                },
                "timestamp": "2023-12-16T12:00:00",
                "metadata": {
                    "agent_id": "agent-123",
                    "agent_name": "MarketAnalystAgent",
                    "analysis_depth": "detailed"
                },
                "shared_memory": {
                    "sqlite_report_id": "market_analysis_20231216_120000",
                    "redis_cache_key": "analysis:market_analysis_20231216_120000"
                }
            }
        }
    }
