"""
LangGraph integration for Engineer agent workflow orchestration.
"""

import logging
from typing import TypedDict, List, Annotated, Dict, Any, Optional
from datetime import datetime

try:
    from langgraph.graph import StateGraph, END
    from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
    from langchain_core.runnables import RunnableLambda
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False
    # Mock classes for when LangGraph is not available
    class StateGraph:
        def __init__(self, state_type):
            self.nodes = {}
            self.edges = {}
            self.conditional_edges = {}
            self.entry_point = None
            
        def add_node(self, name, func):
            self.nodes[name] = func
            
        def add_edge(self, from_node, to_node):
            self.edges[from_node] = to_node
            
        def add_conditional_edges(self, from_node, condition_func, mappings):
            self.conditional_edges[from_node] = (condition_func, mappings)
            
        def set_entry_point(self, node):
            self.entry_point = node
            
        def compile(self):
            return MockGraph()
    
    class END:
        pass
    
    class BaseMessage:
        pass
        
    class HumanMessage(BaseMessage):
        pass
        
    class AIMessage(BaseMessage):
        pass
        
    class RunnableLambda:
        def __init__(self, func):
            self.func = func

class MockGraph:
    def __init__(self):
        pass
        
    async def ainvoke(self, state, config):
        return state

from ..models import (
    EngineerRequest, EngineerResponse, ArchitectOutput, CodePatch, 
    DependencyManifest, LanguageType, TaskStatus
)


class EngineerState(TypedDict):
    """State management for Engineer agent LangGraph workflow."""
    request: EngineerRequest
    architect_output: Optional[ArchitectOutput]
    code_patches: List[CodePatch]
    dependency_manifests: List[DependencyManifest]
    diff_summary: str
    status: TaskStatus
    error_message: Optional[str]
    current_step: str
    messages: List[BaseMessage]


class LangGraphEngineer:
    """
    LangGraph workflow orchestrator for Engineer agent.
    Handles the flow from Architect outputs to code generation.
    """
    
    def __init__(self, engineer_agent):
        self.engineer_agent = engineer_agent
        self.logger = logging.getLogger(__name__)
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow."""
        if not LANGGRAPH_AVAILABLE:
            self.logger.warning("LangGraph not available, using mock workflow")
            return MockGraph()
            
        graph = StateGraph(EngineerState)
        
        # Add nodes
        graph.add_node("validate_input", self._validate_input)
        graph.add_node("analyze_requirements", self._analyze_requirements)
        graph.add_node("generate_code", self._generate_code)
        graph.add_node("manage_dependencies", self._manage_dependencies)
        graph.add_node("summarize_changes", self._summarize_changes)
        graph.add_node("store_memory", self._store_memory)
        graph.add_node("finalize", self._finalize)
        
        # Set entry point
        graph.set_entry_point("validate_input")
        
        # Add edges
        graph.add_edge("validate_input", "analyze_requirements")
        graph.add_edge("analyze_requirements", "generate_code")
        graph.add_edge("generate_code", "manage_dependencies")
        graph.add_edge("manage_dependencies", "summarize_changes")
        graph.add_edge("summarize_changes", "store_memory")
        graph.add_edge("store_memory", "finalize")
        graph.add_edge("finalize", END)
        
        # Add conditional edges for error handling
        graph.add_conditional_edges(
            "validate_input",
            self._handle_validation_result,
            {
                "proceed": "analyze_requirements",
                "error": "finalize"
            }
        )
        
        return graph.compile()
    
    async def execute_workflow(self, request: EngineerRequest) -> EngineerResponse:
        """
        Execute the complete LangGraph workflow.
        
        Args:
            request: EngineerRequest containing task details
            
        Returns:
            EngineerResponse with complete results
        """
        self.logger.info(f"Starting LangGraph workflow for task: {request.task_id}")
        
        # Initialize state
        initial_state = EngineerState(
            request=request,
            architect_output=request.architect_output,
            code_patches=[],
            dependency_manifests=[],
            diff_summary="",
            status=TaskStatus.PENDING,
            error_message=None,
            current_step="validate_input",
            messages=[]
        )
        
        # Execute workflow
        try:
            config = {"configurable": {"thread_id": f"engineer_{request.task_id}"}}
            final_state = await self.graph.ainvoke(initial_state, config)
            
            # Convert to response
            return EngineerResponse(
                task_id=request.task_id,
                status=final_state["status"],
                code_patches=final_state["code_patches"],
                dependency_manifests=final_state["dependency_manifests"],
                diff_summary=final_state["diff_summary"],
                error_message=final_state["error_message"],
                artifacts={
                    "current_step": final_state["current_step"],
                    "message_count": len(final_state["messages"])
                }
            )
            
        except Exception as e:
            self.logger.error(f"Workflow execution failed: {e}")
            return EngineerResponse(
                task_id=request.task_id,
                status=TaskStatus.FAILED,
                error_message=str(e)
            )
    
    def _validate_input(self, state: EngineerState) -> EngineerState:
        """Validate input parameters and requirements."""
        self.logger.info("Validating input parameters")
        
        request = state["request"]
        errors = []
        
        # Validate required fields
        if not request.operations:
            errors.append("No operations specified")
        
        if "generate" in request.operations and not request.architect_output:
            errors.append("Architect output required for generate operation")
        
        # Validate language focus
        if request.language_focus not in [LanguageType.KOTLIN, LanguageType.JAVA]:
            errors.append(f"Unsupported language: {request.language_focus}")
        
        if errors:
            state["status"] = TaskStatus.FAILED
            state["error_message"] = "; ".join(errors)
            state["messages"].append(AIMessage(content=f"Validation failed: {'; '.join(errors)}"))
        else:
            state["status"] = TaskStatus.RUNNING
            state["messages"].append(AIMessage(content="Input validation passed"))
        
        return state
    
    def _analyze_requirements(self, state: EngineerState) -> EngineerState:
        """Analyze architect output and extract requirements."""
        self.logger.info("Analyzing architect requirements")
        
        request = state["request"]
        architect_output = state["architect_output"]
        
        if architect_output:
            # Analyze the architect output structure
            analysis = {
                "module_count": len(architect_output.code_structure),
                "dependency_count": len(architect_output.dependencies_needed),
                "complexity_score": self._calculate_complexity(architect_output),
                "language_match": architect_output.module_specification.get("language") == request.language_focus.value
            }
            
            state["messages"].append(AIMessage(
                content=f"Requirements analysis: {analysis}"
            ))
        else:
            state["messages"].append(AIMessage(
                content="No architect output provided, proceeding with basic generation"
            ))
        
        return state
    
    def _generate_code(self, state: EngineerState) -> EngineerState:
        """Generate code patches using the engineer agent."""
        self.logger.info("Generating code patches")
        
        request = state["request"]
        code_patches = []
        
        try:
            for operation in request.operations:
                if operation == "generate" and request.architect_output:
                    patches = self.engineer_agent.generate_code(
                        request.architect_output,
                        request.language_focus,
                        request.safe_mode
                    )
                    code_patches.extend(patches)
                    
                elif operation == "refactor":
                    # Handle refactoring - would need existing code
                    state["messages"].append(AIMessage(
                        content="Refactoring operation requires existing code"
                    ))
            
            state["code_patches"] = code_patches
            state["messages"].append(AIMessage(
                content=f"Generated {len(code_patches)} code patches"
            ))
            
        except Exception as e:
            state["status"] = TaskStatus.FAILED
            state["error_message"] = f"Code generation failed: {e}"
            state["messages"].append(AIMessage(
                content=f"Code generation failed: {e}"
            ))
        
        return state
    
    def _manage_dependencies(self, state: EngineerState) -> EngineerState:
        """Manage Gradle dependencies."""
        self.logger.info("Managing dependencies")
        
        request = state["request"]
        dependencies = []
        
        try:
            if request.architect_output:
                dependencies = request.architect_output.dependencies_needed
            
            managed_deps = self.engineer_agent.manage_gradle_dependencies(dependencies)
            state["dependency_manifests"] = managed_deps
            
            state["messages"].append(AIMessage(
                content=f"Managed {len(managed_deps)} dependencies"
            ))
            
        except Exception as e:
            state["status"] = TaskStatus.FAILED
            state["error_message"] = f"Dependency management failed: {e}"
            state["messages"].append(AIMessage(
                content=f"Dependency management failed: {e}"
            ))
        
        return state
    
    def _summarize_changes(self, state: EngineerState) -> EngineerState:
        """Summarize the generated changes."""
        self.logger.info("Summarizing changes")
        
        try:
            diff_summary = self.engineer_agent.summarize_diff(state["code_patches"])
            state["diff_summary"] = diff_summary
            
            state["messages"].append(AIMessage(
                content="Changes summarized successfully"
            ))
            
        except Exception as e:
            state["status"] = TaskStatus.FAILED
            state["error_message"] = f"Summarization failed: {e}"
            state["messages"].append(AIMessage(
                content=f"Summarization failed: {e}"
            ))
        
        return state
    
    def _store_memory(self, state: EngineerState) -> EngineerState:
        """Store results in shared memory."""
        self.logger.info("Storing results in memory")
        
        try:
            # Store in shared memory
            self.engineer_agent._store_task_results(
                state["request"],
                state["code_patches"],
                state["dependency_manifests"]
            )
            
            state["messages"].append(AIMessage(
                content="Results stored in shared memory"
            ))
            
        except Exception as e:
            state["messages"].append(AIMessage(
                content=f"Memory storage warning: {e}"
            ))
        
        return state
    
    def _finalize(self, state: EngineerState) -> EngineerState:
        """Finalize the workflow execution."""
        self.logger.info("Finalizing workflow")
        
        if state["status"] == TaskStatus.RUNNING:
            state["status"] = TaskStatus.COMPLETED
        
        state["messages"].append(AIMessage(
            content=f"Workflow completed with status: {state['status'].value}"
        ))
        
        return state
    
    def _handle_validation_result(self, state: EngineerState) -> str:
        """Handle validation results and route to next step."""
        if state["status"] == TaskStatus.FAILED:
            return "error"
        return "proceed"
    
    def _calculate_complexity(self, architect_output: ArchitectOutput) -> float:
        """Calculate complexity score for the module."""
        base_score = 1.0
        
        # Factor in code structure complexity
        structure_complexity = len(architect_output.code_structure) * 0.5
        
        # Factor in dependency count
        dependency_complexity = len(architect_output.dependencies_needed) * 0.2
        
        # Factor in design patterns
        pattern_complexity = len(architect_output.design_patterns) * 0.3
        
        return min(base_score + structure_complexity + dependency_complexity + pattern_complexity, 10.0)