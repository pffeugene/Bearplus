"""Market Analyst Agent for market research and analysis."""

from typing import Any, Dict, List, Optional
from datetime import datetime
import json

from langchain.prompts import ChatPromptTemplate
from langchain.schema import HumanMessage, SystemMessage
from langchain_community.llms import Ollama

from metadevdroid.agents.base import BaseAgent


class MarketAnalystAgent(BaseAgent):
    """Market Analyst Agent for orchestrating market research tasks.
    
    Handles market-trend analysis, competitor research, and niche discovery
    using LangChain/LangGraph with Ollama models.
    """
    
    MARKET_TREND_PROMPT = """You are a market trend analyst. Analyze the current market trends 
for the following domain: {domain}

Consider:
- Current market size and growth rate
- Emerging trends and technologies
- Consumer behavior patterns
- Market opportunities and threats

Provide a structured analysis with key insights."""

    COMPETITOR_ANALYSIS_PROMPT = """You are a competitive intelligence analyst. Analyze the 
following competitors in the {domain} domain:

Competitors: {competitors}

For each competitor, evaluate:
- Market position and share
- Key strengths and weaknesses
- Product/service offerings
- Pricing strategy
- Unique value propositions

Provide a comparative analysis with actionable insights."""

    NICHE_DISCOVERY_PROMPT = """You are a niche market discovery specialist. Identify potential 
niche opportunities in the {domain} domain.

Consider:
- Underserved market segments
- Emerging customer needs
- Gaps in current offerings
- Innovation opportunities

Provide a list of promising niches with justification."""
    
    def __init__(
        self,
        agent_id: Optional[str] = None,
        name: str = "MarketAnalystAgent",
        config: Optional[Dict[str, Any]] = None,
        llm_model: str = "llama2",
        llm_base_url: str = "http://localhost:11434",
    ):
        """Initialize Market Analyst Agent.
        
        Args:
            agent_id: Unique identifier for this agent instance
            name: Human-readable name for the agent
            config: Configuration dictionary
            llm_model: Ollama model to use for analysis
            llm_base_url: Base URL for Ollama API
        """
        super().__init__(agent_id=agent_id, name=name, config=config)
        
        self.llm_model = config.get("llm_model", llm_model) if config else llm_model
        self.llm_base_url = config.get("llm_base_url", llm_base_url) if config else llm_base_url
        
        try:
            self.llm = Ollama(model=self.llm_model, base_url=self.llm_base_url)
        except Exception as e:
            self.llm = None
            self.update_state("llm_error", str(e))
    
    async def validate_inputs(self, inputs: Dict[str, Any]) -> bool:
        """Validate input data for market analysis.
        
        Args:
            inputs: Input data containing target_domain and optional competitors
            
        Returns:
            True if inputs are valid, False otherwise
        """
        if "target_domain" not in inputs:
            return False
        
        if not isinstance(inputs["target_domain"], str):
            return False
        
        if "competitors" in inputs:
            if not isinstance(inputs["competitors"], list):
                return False
        
        return True
    
    async def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Execute market analysis workflow.
        
        Args:
            inputs: Dictionary containing:
                - target_domain: Domain to analyze
                - competitors: List of competitor names (optional)
                - analysis_depth: "quick" or "detailed" (default: "detailed")
                - include_trends: Whether to include trend analysis (default: True)
                - include_competitors: Whether to analyze competitors (default: True)
                - include_niches: Whether to discover niches (default: True)
                
        Returns:
            Dictionary containing:
                - status: Execution status
                - analysis_id: Unique ID for this analysis
                - target_domain: Domain that was analyzed
                - market_trends: Market trend analysis results
                - competitor_analysis: Competitor analysis results
                - niche_opportunities: Niche discovery results
                - timestamp: Analysis timestamp
                - metadata: Additional metadata
        """
        if not await self.validate_inputs(inputs):
            return {
                "status": "error",
                "error": "Invalid inputs",
                "timestamp": datetime.utcnow().isoformat(),
            }
        
        analysis_id = f"market_analysis_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        target_domain = inputs["target_domain"]
        competitors = inputs.get("competitors", [])
        analysis_depth = inputs.get("analysis_depth", "detailed")
        
        include_trends = inputs.get("include_trends", True)
        include_competitors = inputs.get("include_competitors", True)
        include_niches = inputs.get("include_niches", True)
        
        results = {
            "status": "success",
            "analysis_id": analysis_id,
            "target_domain": target_domain,
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": {
                "agent_id": self.agent_id,
                "agent_name": self.name,
                "analysis_depth": analysis_depth,
            }
        }
        
        # Execute market trend analysis
        if include_trends:
            market_trends = await self._analyze_market_trends(target_domain, analysis_depth)
            results["market_trends"] = market_trends
        
        # Execute competitor analysis
        if include_competitors and competitors:
            competitor_analysis = await self._analyze_competitors(
                target_domain, competitors, analysis_depth
            )
            results["competitor_analysis"] = competitor_analysis
        
        # Execute niche discovery
        if include_niches:
            niche_opportunities = await self._discover_niches(target_domain, analysis_depth)
            results["niche_opportunities"] = niche_opportunities
        
        # Store in shared memory (to be implemented by orchestrator)
        self.update_state("last_analysis", results)
        
        return results
    
    async def _analyze_market_trends(
        self, domain: str, depth: str = "detailed"
    ) -> Dict[str, Any]:
        """Analyze market trends for the target domain.
        
        Args:
            domain: Target domain to analyze
            depth: Analysis depth ("quick" or "detailed")
            
        Returns:
            Dictionary containing market trend analysis
        """
        prompt = self.MARKET_TREND_PROMPT.format(domain=domain)
        
        if self.llm is None:
            # Return mock data if LLM is not available (for testing)
            return {
                "summary": f"Market trend analysis for {domain}",
                "market_size": "Growing rapidly",
                "growth_rate": "15-20% annually",
                "key_trends": [
                    "Increasing adoption of AI technologies",
                    "Shift towards cloud-based solutions",
                    "Growing demand for automation"
                ],
                "opportunities": [
                    "AI-powered analytics",
                    "Integration capabilities"
                ],
                "threats": [
                    "Market saturation",
                    "Regulatory challenges"
                ],
                "depth": depth,
            }
        
        try:
            response = self.llm.invoke(prompt)
            return {
                "summary": response[:200] if len(response) > 200 else response,
                "full_analysis": response,
                "depth": depth,
                "timestamp": datetime.utcnow().isoformat(),
            }
        except Exception as e:
            return {
                "error": f"Failed to analyze market trends: {str(e)}",
                "depth": depth,
            }
    
    async def _analyze_competitors(
        self, domain: str, competitors: List[str], depth: str = "detailed"
    ) -> Dict[str, Any]:
        """Analyze competitors in the target domain.
        
        Args:
            domain: Target domain
            competitors: List of competitor names
            depth: Analysis depth
            
        Returns:
            Dictionary containing competitor analysis
        """
        competitors_str = ", ".join(competitors)
        prompt = self.COMPETITOR_ANALYSIS_PROMPT.format(
            domain=domain, competitors=competitors_str
        )
        
        if self.llm is None:
            # Return mock data if LLM is not available (for testing)
            competitor_data = []
            for comp in competitors:
                competitor_data.append({
                    "name": comp,
                    "market_position": "Strong",
                    "strengths": ["Brand recognition", "Market share"],
                    "weaknesses": ["Limited innovation", "High pricing"],
                    "value_proposition": f"Leading provider in {domain}",
                })
            
            return {
                "summary": f"Competitive analysis for {len(competitors)} competitors",
                "competitors": competitor_data,
                "key_insights": [
                    "Market is competitive with established players",
                    "Opportunities exist for differentiation"
                ],
                "depth": depth,
            }
        
        try:
            response = self.llm.invoke(prompt)
            return {
                "summary": response[:200] if len(response) > 200 else response,
                "full_analysis": response,
                "competitors_analyzed": competitors,
                "depth": depth,
                "timestamp": datetime.utcnow().isoformat(),
            }
        except Exception as e:
            return {
                "error": f"Failed to analyze competitors: {str(e)}",
                "depth": depth,
            }
    
    async def _discover_niches(
        self, domain: str, depth: str = "detailed"
    ) -> Dict[str, Any]:
        """Discover niche opportunities in the target domain.
        
        Args:
            domain: Target domain
            depth: Analysis depth
            
        Returns:
            Dictionary containing niche opportunities
        """
        prompt = self.NICHE_DISCOVERY_PROMPT.format(domain=domain)
        
        if self.llm is None:
            # Return mock data if LLM is not available (for testing)
            return {
                "summary": f"Niche opportunities in {domain}",
                "niches": [
                    {
                        "name": "SMB Market",
                        "description": "Small to medium businesses seeking affordable solutions",
                        "opportunity_score": 8.5,
                        "rationale": "Underserved segment with growing needs"
                    },
                    {
                        "name": "Industry-Specific Solutions",
                        "description": "Vertical-specific implementations",
                        "opportunity_score": 7.8,
                        "rationale": "Generic solutions don't meet specific needs"
                    }
                ],
                "depth": depth,
            }
        
        try:
            response = self.llm.invoke(prompt)
            return {
                "summary": response[:200] if len(response) > 200 else response,
                "full_analysis": response,
                "depth": depth,
                "timestamp": datetime.utcnow().isoformat(),
            }
        except Exception as e:
            return {
                "error": f"Failed to discover niches: {str(e)}",
                "depth": depth,
            }
    
    def get_supported_analyses(self) -> List[str]:
        """Get list of supported analysis types.
        
        Returns:
            List of analysis type names
        """
        return ["market_trends", "competitor_analysis", "niche_discovery"]
