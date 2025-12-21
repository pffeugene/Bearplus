"""Code analysis and development agent using LangChain."""

from typing import Dict, Any, Optional, List
from langchain.tools import BaseTool, tool
from langchain.schema import Document

from metadevdroid.agents.base_agent import BaseAgent
from metadevdroid.core.logging import get_logger

logger = get_logger(__name__)


@tool
def analyze_code_syntax(code: str) -> str:
    """Analyze code for syntax errors and basic issues.
    
    Args:
        code: Source code to analyze
        
    Returns:
        Analysis results
    """
    # Basic syntax analysis - in a real implementation, this would use
    # proper AST parsing for the specific language
    issues = []
    
    # Check for common Python issues
    if "import " in code and "from " in code:
        issues.append("Mixed import styles detected")
    
    if code.count("(") != code.count(")"):
        issues.append("Unbalanced parentheses")
        
    if code.count("{") != code.count("}"):
        issues.append("Unbalanced braces")
        
    if code.count("[") != code.count("]"):
        issues.append("Unbalanced brackets")
    
    if not issues:
        return "No obvious syntax issues detected"
    
    return f"Potential issues found:\n" + "\n".join(f"- {issue}" for issue in issues)


@tool
def suggest_code_improvements(code: str) -> str:
    """Suggest code improvements and best practices.
    
    Args:
        code: Source code to analyze
        
    Returns:
        Improvement suggestions
    """
    suggestions = []
    
    # Basic improvement suggestions
    if len(code.split('\n')) > 50:
        suggestions.append("Consider breaking this code into smaller functions")
    
    if "print(" in code:
        suggestions.append("Consider using proper logging instead of print statements")
    
    if "try:" in code and "except:" in code:
        if "Exception" in code:
            suggestions.append("Consider catching specific exceptions instead of generic Exception")
    
    if not suggestions:
        return "No obvious improvements suggested. Code looks good!"
    
    return "Suggested improvements:\n" + "\n".join(f"- {suggestion}" for suggestion in suggestions)


@tool
def generate_documentation(code: str) -> str:
    """Generate basic documentation for code.
    
    Args:
        code: Source code to document
        
    Returns:
        Generated documentation
    """
    # Extract function and class definitions for basic documentation
    lines = code.split('\n')
    doc_sections = []
    
    for line in lines:
        line = line.strip()
        if line.startswith('def ') or line.startswith('class '):
            doc_sections.append(f"## {line}")
    
    if not doc_sections:
        return "No functions or classes found to document."
    
    return "Code Documentation:\n\n" + "\n".join(doc_sections)


class CodeAgent(BaseAgent):
    """Agent specialized in code analysis and development assistance."""

    def __init__(self) -> None:
        """Initialize the code agent."""
        tools = [analyze_code_syntax, suggest_code_improvements, generate_documentation]
        
        super().__init__(
            agent_id="code_agent",
            name="Code Analysis Agent",
            description="Specialized agent for code analysis, syntax checking, and development assistance",
            tools=tools,
            system_prompt=self._get_default_system_prompt()
        )

    def _get_default_system_prompt(self) -> str:
        """Get the default system prompt for the code agent."""
        return """You are a code analysis expert. Your role is to help developers with:

1. Analyzing code for syntax errors and issues
2. Suggesting improvements and best practices  
3. Generating documentation
4. Code review and optimization

When given code to analyze:
- First use the analyze_code_syntax tool to check for syntax issues
- Then use suggest_code_improvements to get improvement suggestions
- Finally provide a comprehensive analysis

Always be constructive and helpful in your responses. Focus on specific, actionable recommendations.

Current conversation: {chat_history}

User query: {input}

Agent scratchpad: {agent_scratchpad}"""

    async def analyze_codebase(self, files: List[str]) -> Dict[str, Any]:
        """Analyze multiple code files.
        
        Args:
            files: List of file paths to analyze
            
        Returns:
            Analysis results for all files
        """
        results = {}
        
        for file_path in files:
            try:
                # In a real implementation, you'd read the actual file
                # For now, we'll simulate file analysis
                result = await self.execute(f"Analyze the code in {file_path}")
                results[file_path] = result
            except Exception as e:
                logger.error(f"Error analyzing file {file_path}: {e}")
                results[file_path] = {"error": str(e)}
        
        return results

    async def suggest_refactoring(self, code: str, refactoring_type: str = "general") -> Dict[str, Any]:
        """Suggest refactoring improvements.
        
        Args:
            code: Source code to refactor
            refactoring_type: Type of refactoring (general, performance, readability)
            
        Returns:
            Refactoring suggestions
        """
        query = f"Suggest {refactoring_type} refactoring improvements for this code:"
        query += f"\n\n{code}"
        
        return await self.execute(query)

    async def generate_test_suggestions(self, code: str) -> Dict[str, Any]:
        """Generate test suggestions for code.
        
        Args:
            code: Source code to generate tests for
            
        Returns:
            Test suggestions
        """
        query = f"Suggest unit tests for this code:\n\n{code}"
        return await self.execute(query)