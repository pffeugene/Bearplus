"""
Example demonstrating how an orchestrator can instantiate and use the memory service via config.
"""
from metadevdroid.memory import create_memory_service
from metadevdroid.memory.database import create_db_and_tables
from metadevdroid.config.settings import settings


class SimpleOrchestrator:
    """Example orchestrator that uses the memory service."""
    
    def __init__(self):
        create_db_and_tables()
        self.memory = create_memory_service()
        print(f"Orchestrator initialized with memory service")
        print(f"- Database: {settings.database_url}")
        print(f"- Redis enabled: {settings.redis_enabled}")
        print(f"- ChromaDB enabled: {settings.chroma_enabled}")
    
    def create_project_workflow(self, name: str, description: str):
        """Example workflow: Create a project with requirements and tasks."""
        print(f"\n=== Creating project workflow: {name} ===")
        
        project = self.memory.create_project(name=name, description=description)
        print(f"✓ Created project: {project.name} (ID: {project.id})")
        
        requirement = self.memory.create_requirement(
            project_id=project.id,
            title="Implement core functionality",
            description="Core features required for MVP",
            priority=1
        )
        print(f"✓ Created requirement: {requirement.title} (ID: {requirement.id})")
        
        task = self.memory.create_task(
            project_id=project.id,
            requirement_id=requirement.id,
            title="Design database schema",
            description="Design and implement database tables"
        )
        print(f"✓ Created task: {task.title} (ID: {task.id})")
        
        agent_run = self.memory.create_agent_run(
            task_id=task.id,
            agent_name="DesignAgent",
            input_data="Design schema for user management"
        )
        print(f"✓ Created agent run: {agent_run.agent_name} (ID: {agent_run.id})")
        
        return project, requirement, task, agent_run
    
    def query_project_data(self, project_id: int):
        """Query all data for a project."""
        print(f"\n=== Querying project data (ID: {project_id}) ===")
        
        project = self.memory.get_project(project_id)
        if not project:
            print("Project not found!")
            return
        
        print(f"Project: {project.name}")
        print(f"Description: {project.description}")
        
        requirements = self.memory.list_requirements(project_id=project_id)
        print(f"\nRequirements ({len(requirements)}):")
        for req in requirements:
            print(f"  - {req.title} (Priority: {req.priority})")
        
        tasks = self.memory.list_tasks(project_id=project_id)
        print(f"\nTasks ({len(tasks)}):")
        for task in tasks:
            print(f"  - {task.title} (Status: {task.status})")


def main():
    """Run the orchestrator example."""
    orchestrator = SimpleOrchestrator()
    
    project, requirement, task, agent_run = orchestrator.create_project_workflow(
        name="E-commerce Platform",
        description="Build a scalable e-commerce platform"
    )
    
    orchestrator.query_project_data(project.id)
    
    print("\n=== Example completed successfully! ===")


if __name__ == "__main__":
    main()
