"""Development assistant agent for general development tasks."""

from typing import Dict, Any, Optional, List
from langchain.tools import BaseTool, tool

from metadevdroid.agents.base_agent import BaseAgent
from metadevdroid.core.logging import get_logger

logger = get_logger(__name__)


@tool
def generate_project_structure(project_type: str) -> str:
    """Generate a recommended project structure for a given project type.
    
    Args:
        project_type: Type of project (web, api, cli, library, etc.)
        
    Returns:
        Recommended project structure
    """
    structures = {
        "web": """
Recommended web project structure:

project/
├── src/
│   └── project_name/
│       ├── __init__.py
│       ├── main.py
│       ├── models/
│       ├── views/
│       ├── static/
│       └── templates/
├── tests/
├── docs/
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
        """,
        "api": """
Recommended API project structure:

project/
├── src/
│   └── project_name/
│       ├── __init__.py
│       ├── main.py
│       ├── api/
│       ├── core/
│       ├── models/
│       ├── services/
│       └── db/
├── tests/
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
        """,
        "cli": """
Recommended CLI project structure:

project/
├── src/
│   └── project_name/
│       ├── __init__.py
│       ├── cli.py
│       ├── commands/
│       └── utils/
├── tests/
├── pyproject.toml
├── requirements.txt
└── README.md
        """,
        "library": """
Recommended library project structure:

project/
├── src/
│   └── project_name/
│       ├── __init__.py
│       ├── core/
│       └── utils/
├── tests/
├── docs/
├── pyproject.toml
├── requirements-dev.txt
└── README.md
        """
    }
    
    return structures.get(project_type.lower(), "Unknown project type. Please specify web, api, cli, or library.")


@tool
def suggest_best_practices(domain: str) -> str:
    """Suggest best practices for a specific development domain.
    
    Args:
        domain: Development domain (testing, security, performance, etc.)
        
    Returns:
        Best practices for the domain
    """
    practices = {
        "testing": """
Best practices for testing:
1. Write unit tests for all functions and methods
2. Use fixtures and parametrized tests for better coverage
3. Mock external dependencies in tests
4. Use test-driven development (TDD) when possible
5. Keep tests independent and isolated
6. Use meaningful test names that describe the expected behavior
7. Test edge cases and error conditions
8. Maintain good test coverage (aim for >80%)
        """,
        "security": """
Security best practices:
1. Validate and sanitize all user inputs
2. Use parameterized queries to prevent SQL injection
3. Implement proper authentication and authorization
4. Use HTTPS for all communications
5. Keep dependencies updated and patch vulnerabilities
6. Use environment variables for secrets
7. Implement rate limiting for APIs
8. Log security events and monitor for attacks
        """,
        "performance": """
Performance best practices:
1. Use appropriate data structures and algorithms
2. Implement caching for frequently accessed data
3. Optimize database queries and use indexes
4. Minimize HTTP requests and bundle static assets
5. Use asynchronous programming for I/O operations
6. Profile code to identify bottlenecks
7. Implement pagination for large datasets
8. Use connection pooling for database connections
        """,
        "code_quality": """
Code quality best practices:
1. Follow consistent coding standards and style guides
2. Write meaningful variable and function names
3. Keep functions small and focused (single responsibility)
4. Remove dead code and unused imports
5. Use type hints for better code documentation
6. Write docstrings for public APIs
7. Implement proper error handling
8. Use version control and code reviews
        """
    }
    
    return practices.get(domain.lower(), "Unknown domain. Available domains: testing, security, performance, code_quality")


@tool
def generate_docker_config(service_type: str) -> str:
    """Generate basic Docker configuration for different service types.
    
    Args:
        service_type: Type of service (web, api, database, cache)
        
    Returns:
        Docker configuration template
    """
    configs = {
        "web": """
# Dockerfile for web application
FROM python:3.10-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Expose port
EXPOSE 8000

# Run application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
        """,
        "api": """
# Dockerfile for API service
FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \\
    gcc \\
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Run database migrations
RUN python -m alembic upgrade head

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \\
    CMD curl -f http://localhost:8000/health || exit 1

# Run application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
        """,
        "database": """
# Docker Compose service for PostgreSQL
version: '3.8'

services:
  db:
    image: postgres:15
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: apppass
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 30s
      timeout: 10s
      retries: 5

volumes:
  postgres_data:
        """,
        "cache": """
# Redis cache service configuration
redis:
  image: redis:7-alpine
  ports:
    - "6379:6379"
  command: redis-server --appendonly yes
  volumes:
    - redis_data:/data
  healthcheck:
    test: ["CMD", "redis-cli", "ping"]
    interval: 30s
    timeout: 10s
    retries: 5

volumes:
  redis_data:
        """
    }
    
    return configs.get(service_type.lower(), "Unknown service type. Available types: web, api, database, cache")


class DevAssistantAgent(BaseAgent):
    """Agent specialized in general development assistance."""

    def __init__(self) -> None:
        """Initialize the development assistant agent."""
        tools = [generate_project_structure, suggest_best_practices, generate_docker_config]
        
        super().__init__(
            agent_id="dev_assistant",
            name="Development Assistant",
            description="General development assistant for project setup, best practices, and tooling",
            tools=tools,
            system_prompt=self._get_default_system_prompt()
        )

    def _get_default_system_prompt(self) -> str:
        """Get the default system prompt for the development assistant."""
        return """You are a development assistant expert. Your role is to help developers with:

1. Project setup and structure recommendations
2. Best practices for various development domains
3. Tooling and configuration guidance
4. Docker and deployment configurations

When helping with development tasks:
- Provide specific, actionable recommendations
- Include code examples when relevant
- Consider the specific context and requirements
- Suggest modern tools and approaches

Current conversation: {chat_history}

User query: {input}

Agent scratchpad: {agent_scratchpad}"""

    async def setup_new_project(
        self,
        project_name: str,
        project_type: str,
        requirements: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Help set up a new project with structure and configuration.
        
        Args:
            project_name: Name of the project
            project_type: Type of project (web, api, cli, library)
            requirements: Optional list of specific requirements
            
        Returns:
            Project setup recommendations
        """
        query = f"Help me set up a new {project_type} project called '{project_name}'"
        if requirements:
            query += f" with requirements: {', '.join(requirements)}"
            
        return await self.execute(query)

    async def get_technology_recommendations(
        self,
        use_case: str,
        constraints: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Get technology stack recommendations.
        
        Args:
            use_case: Description of the use case
            constraints: Optional list of constraints
            
        Returns:
            Technology recommendations
        """
        query = f"Recommend technology stack for: {use_case}"
        if constraints:
            query += f"\nConstraints: {', '.join(constraints)}"
            
        return await self.execute(query)

    async def troubleshoot_development_issue(self, issue_description: str) -> Dict[str, Any]:
        """Help troubleshoot development issues.
        
        Args:
            issue_description: Description of the development issue
            
        Returns:
            Troubleshooting recommendations
        """
        query = f"Help me troubleshoot this development issue:\n\n{issue_description}"
        return await self.execute(query)