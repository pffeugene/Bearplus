"""LangGraph-based orchestrator for agent workflows."""

from typing import Any, Dict, List, Optional, Callable
from datetime import datetime
import asyncio

from langgraph.graph import StateGraph, END
from langchain.schema import BaseMessage

from metadevdroid.agents.base import BaseAgent
from metadevdroid.agents.market import MarketAnalystAgent
from metadevdroid.shared_memory.memory_manager import SharedMemoryManager


class AgentState(Dict[str, Any]):
    """State container for agent workflow."""
    pass


class AgentOrchestrator:
    """Orchestrator for coordinating agent execution using LangGraph.
    
    Supports:
    - Sequential execution (agents run in order)
    - Parallel execution (agents run concurrently)
    - Conditional routing based on results
    - Shared memory integration
    """
    
    def __init__(
        self,
        memory_manager: Optional[SharedMemoryManager] = None,
    ):
        """Initialize orchestrator.
        
        Args:
            memory_manager: Shared memory manager for storing results
        """
        self.memory_manager = memory_manager or SharedMemoryManager()
        self.agents: Dict[str, BaseAgent] = {}
        self.graph: Optional[StateGraph] = None
        self.workflow_compiled = False
    
    def register_agent(
        self,
        agent: BaseAgent,
        node_name: Optional[str] = None,
    ) -> str:
        """Register an agent with the orchestrator.
        
        Args:
            agent: Agent instance to register
            node_name: Optional custom name for the agent node
            
        Returns:
            Node name for the registered agent
        """
        node_name = node_name or agent.name
        self.agents[node_name] = agent
        self.workflow_compiled = False  # Need to recompile workflow
        return node_name
    
    def build_sequential_workflow(
        self,
        agent_sequence: List[str],
        start_agent: Optional[str] = None,
    ) -> StateGraph:
        """Build a sequential workflow where agents run in order.
        
        Args:
            agent_sequence: List of agent node names in execution order
            start_agent: Optional agent to start with (defaults to first in sequence)
            
        Returns:
            Compiled StateGraph workflow
        """
        workflow = StateGraph(AgentState)
        
        # Add agent nodes
        for agent_name in agent_sequence:
            if agent_name not in self.agents:
                raise ValueError(f"Agent '{agent_name}' not registered")
            
            agent = self.agents[agent_name]
            workflow.add_node(
                agent_name,
                self._create_agent_node(agent, agent_name)
            )
        
        # Add sequential edges
        start = start_agent or agent_sequence[0]
        workflow.set_entry_point(start)
        
        for i in range(len(agent_sequence) - 1):
            workflow.add_edge(agent_sequence[i], agent_sequence[i + 1])
        
        # End after last agent
        workflow.add_edge(agent_sequence[-1], END)
        
        self.graph = workflow
        self.workflow_compiled = True
        return workflow
    
    def build_parallel_workflow(
        self,
        agent_groups: List[List[str]],
    ) -> StateGraph:
        """Build a workflow with parallel execution groups.
        
        Each group runs in parallel, but groups execute sequentially.
        
        Args:
            agent_groups: List of agent groups, where each group runs in parallel
            
        Returns:
            Compiled StateGraph workflow
        """
        workflow = StateGraph(AgentState)
        
        # Add all agent nodes
        all_agents = [agent for group in agent_groups for agent in group]
        for agent_name in all_agents:
            if agent_name not in self.agents:
                raise ValueError(f"Agent '{agent_name}' not registered")
            
            agent = self.agents[agent_name]
            workflow.add_node(
                agent_name,
                self._create_agent_node(agent, agent_name)
            )
        
        # Set entry point to first group
        if agent_groups:
            workflow.set_entry_point(agent_groups[0][0])
            
            # Connect parallel groups
            for i, group in enumerate(agent_groups):
                if i == 0:
                    # First group - already set as entry point
                    pass
                else:
                    # Connect previous group to current group
                    prev_group = agent_groups[i - 1]
                    for prev_agent in prev_group:
                        for curr_agent in group:
                            workflow.add_edge(prev_agent, curr_agent)
                
                # If this is the last group, connect to END
                if i == len(agent_groups) - 1:
                    for agent_name in group:
                        workflow.add_edge(agent_name, END)
        
        self.graph = workflow
        self.workflow_compiled = True
        return workflow
    
    def _create_agent_node(
        self,
        agent: BaseAgent,
        node_name: str,
    ) -> Callable:
        """Create a node function for an agent.
        
        Args:
            agent: Agent instance
            node_name: Node name for logging
            
        Returns:
            Async function that executes the agent
        """
        async def agent_node(state: AgentState) -> AgentState:
            """Execute agent and update state."""
            print(f"Executing agent: {node_name}")
            
            # Get inputs from state
            inputs = state.get("inputs", {})
            
            # Execute agent
            try:
                results = await agent.execute(inputs)
                
                # Store results in state
                state[f"{node_name}_results"] = results
                
                # Store in shared memory if successful
                if results.get("status") == "success" and "analysis_id" in results:
                    self.memory_manager.store_analysis(
                        analysis_id=results["analysis_id"],
                        agent_id=agent.agent_id,
                        agent_name=agent.name,
                        target_domain=results.get("target_domain", "unknown"),
                        analysis_data=results,
                    )
                
                # Update execution log
                execution_log = state.get("execution_log", [])
                execution_log.append({
                    "agent": node_name,
                    "timestamp": datetime.utcnow().isoformat(),
                    "status": results.get("status", "unknown"),
                })
                state["execution_log"] = execution_log
                
            except Exception as e:
                print(f"Error executing agent {node_name}: {e}")
                state[f"{node_name}_error"] = str(e)
                
                execution_log = state.get("execution_log", [])
                execution_log.append({
                    "agent": node_name,
                    "timestamp": datetime.utcnow().isoformat(),
                    "status": "error",
                    "error": str(e),
                })
                state["execution_log"] = execution_log
            
            return state
        
        return agent_node
    
    async def execute_workflow(
        self,
        inputs: Dict[str, Any],
        workflow_type: str = "sequential",
    ) -> Dict[str, Any]:
        """Execute the configured workflow.
        
        Args:
            inputs: Input data for the workflow
            workflow_type: Type of workflow ("sequential" or "parallel")
            
        Returns:
            Final state with all agent results
        """
        if not self.workflow_compiled or not self.graph:
            # Build default workflow with all agents
            agent_names = list(self.agents.keys())
            if workflow_type == "parallel":
                self.build_parallel_workflow([agent_names])
            else:
                self.build_sequential_workflow(agent_names)
        
        # Initialize state
        initial_state = AgentState({
            "inputs": inputs,
            "execution_log": [],
            "started_at": datetime.utcnow().isoformat(),
        })
        
        # Compile and execute
        app = self.graph.compile()
        final_state = await app.ainvoke(initial_state)
        
        final_state["completed_at"] = datetime.utcnow().isoformat()
        return final_state
    
    async def execute_agent(
        self,
        agent_name: str,
        inputs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Execute a single agent directly (bypass workflow).
        
        Args:
            agent_name: Name of the agent to execute
            inputs: Input data for the agent
            
        Returns:
            Agent execution results
        """
        if agent_name not in self.agents:
            raise ValueError(f"Agent '{agent_name}' not registered")
        
        agent = self.agents[agent_name]
        results = await agent.execute(inputs)
        
        # Store in shared memory if successful
        if results.get("status") == "success" and "analysis_id" in results:
            self.memory_manager.store_analysis(
                analysis_id=results["analysis_id"],
                agent_id=agent.agent_id,
                agent_name=agent.name,
                target_domain=results.get("target_domain", "unknown"),
                analysis_data=results,
            )
        
        return results
    
    def get_agent(self, agent_name: str) -> Optional[BaseAgent]:
        """Get a registered agent by name.
        
        Args:
            agent_name: Agent node name
            
        Returns:
            Agent instance or None if not found
        """
        return self.agents.get(agent_name)
    
    def list_agents(self) -> List[str]:
        """List all registered agents.
        
        Returns:
            List of agent node names
        """
        return list(self.agents.keys())
