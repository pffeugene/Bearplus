"""Command-line interface for MetaDevDroid.

This module provides a CLI interface for interacting with MetaDevDroid agents
through the terminal, allowing users to access AI assistance from the command line.
"""

import asyncio
import sys
from typing import Optional
from datetime import datetime

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Prompt
from rich.syntax import Syntax
from rich.table import Table

from metadevdroid.agents.code_agent import CodeAgent
from metadevdroid.agents.dev_assistant_agent import DevAssistantAgent
from metadevdroid.core.logging import get_logger

logger = get_logger(__name__)
console = Console()


def create_cli_app() -> click.Group:
    """Create the CLI application.
    
    Returns:
        Click CLI application
    """
    
    @click.group()
    @click.option('--debug', is_flag=True, help='Enable debug mode')
    def cli(debug: bool) -> None:
        """MetaDevDroid - AI-Powered Development Assistant CLI."""
        if debug:
            import logging
            logging.basicConfig(level=logging.DEBUG)
    
    @cli.command()
    @click.argument('code', required=False)
    @click.option('--file', '-f', type=click.Path(exists=True), help='Analyze code from file')
    @click.option('--output', '-o', type=click.Path(), help='Save results to file')
    def code(code: Optional[str], file: Optional[str], output: Optional[str]) -> None:
        """Analyze code using the Code Analysis Agent."""
        async def analyze_code():
            agent = CodeAgent()
            
            try:
                # Get code input
                if file:
                    with open(file, 'r') as f:
                        code_content = f.read()
                    console.print(f"Analyzing code from file: [blue]{file}[/blue]")
                elif code:
                    code_content = code
                    console.print("Analyzing provided code...")
                else:
                    console.print("Please provide code to analyze:")
                    code_content = Prompt.ask("Code")
                
                if not code_content.strip():
                    console.print("[red]Error: No code provided[/red]")
                    return
                
                # Analyze code
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console
                ) as progress:
                    task = progress.add_task("Analyzing code...", total=None)
                    result = await agent.execute(code_content)
                
                # Display results
                display_result(result, output)
                
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
            finally:
                await agent.close()
        
        asyncio.run(analyze_code())
    
    @cli.command()
    @click.argument('query', required=False)
    @click.option('--interactive', '-i', is_flag=True, help='Start interactive session')
    def assist(query: Optional[str], interactive: bool) -> None:
        """Get development assistance."""
        async def dev_assist():
            agent = DevAssistantAgent()
            
            try:
                if interactive:
                    console.print(Panel.fit(
                        "[bold blue]Development Assistant Interactive Mode[/bold blue]\n"
                        "Type 'exit' or 'quit' to end the session",
                        border_style="blue"
                    ))
                    
                    while True:
                        user_query = Prompt.ask("\n[bold]Your question[/bold]")
                        
                        if user_query.lower() in ['exit', 'quit', 'q']:
                            console.print("[yellow]Goodbye![/yellow]")
                            break
                        
                        if not user_query.strip():
                            continue
                        
                        console.print("[dim]Processing...[/dim]")
                        
                        with Progress(
                            SpinnerColumn(),
                            TextColumn("[progress.description]{task.description}"),
                            console=console
                        ) as progress:
                            task = progress.add_task("Thinking...", total=None)
                            result = await agent.execute(user_query)
                        
                        display_result(result)
                        
                else:
                    if not query:
                        console.print("Please provide a query or use --interactive mode")
                        return
                    
                    with Progress(
                        SpinnerColumn(),
                        TextColumn("[progress.description]{task.description}"),
                        console=console
                    ) as progress:
                        task = progress.add_task("Processing query...", total=None)
                        result = await agent.execute(query)
                    
                    display_result(result)
                    
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
            finally:
                await agent.close()
        
        asyncio.run(dev_assist())
    
    @cli.command()
    def agents() -> None:
        """List available agents and their capabilities."""
        async def list_agents():
            try:
                code_agent = CodeAgent()
                dev_agent = DevAssistantAgent()
                
                table = Table(title="Available Agents")
                table.add_column("Agent ID", style="cyan")
                table.add_column("Name", style="green")
                table.add_column("Description", style="yellow")
                table.add_column("Tools", style="blue")
                
                # Code Agent
                code_info = code_agent.get_info()
                table.add_row(
                    code_info['agent_id'],
                    code_info['name'],
                    code_info['description'],
                    ", ".join(code_info['tools'])
                )
                
                # Dev Assistant Agent
                dev_info = dev_agent.get_info()
                table.add_row(
                    dev_info['agent_id'],
                    dev_info['name'],
                    dev_info['description'],
                    ", ".join(dev_info['tools'])
                )
                
                console.print(table)
                
                # Cleanup
                await code_agent.close()
                await dev_agent.close()
                
            except Exception as e:
                console.print(f"[red]Error listing agents: {e}[/red]")
        
        asyncio.run(list_agents())
    
    @cli.command()
    @click.option('--session-id', help='Session ID to show history for')
    def memory(session_id: Optional[str]) -> None:
        """Show agent memory information."""
        async def show_memory():
            try:
                code_agent = CodeAgent()
                dev_agent = DevAssistantAgent()
                
                console.print(Panel.fit(
                    "[bold blue]Agent Memory Information[/bold blue]",
                    border_style="blue"
                ))
                
                if session_id:
                    console.print(f"\n[bold]Session ID:[/bold] {session_id}")
                    
                    code_memory = await code_agent.get_memory_summary(session_id)
                    dev_memory = await dev_agent.get_memory_summary(session_id)
                    
                    # Display session-specific memory
                    console.print("\n[bold cyan]Code Agent Memory:[/bold cyan]")
                    console.print(f"  Chat History Count: {code_memory['chat_history_count']}")
                    console.print(f"  Vector Store Stats: {code_memory['vector_store_stats']}")
                    
                    console.print("\n[bold cyan]Dev Assistant Memory:[/bold cyan]")
                    console.print(f"  Chat History Count: {dev_memory['chat_history_count']}")
                    console.print(f"  Vector Store Stats: {dev_memory['vector_store_stats']}")
                else:
                    console.print("\n[bold yellow]Note:[/bold yellow] Specify --session-id to view specific session memory")
                    console.print("Sessions are created automatically when you interact with agents")
                
                await code_agent.close()
                await dev_agent.close()
                
            except Exception as e:
                console.print(f"[red]Error showing memory: {e}[/red]")
        
        asyncio.run(show_memory())
    
    @cli.command()
    def version() -> None:
        """Show version information."""
        from metadevdroid.config import get_settings
        
        settings = get_settings()
        console.print(Panel.fit(
            f"[bold blue]MetaDevDroid CLI[/bold blue]\n\n"
            f"Version: {settings.app_version}\n"
            f"Environment: {settings.environment}\n"
            f"Ollama Model: {settings.ollama_model}\n"
            f"Debug Mode: {settings.debug}",
            border_style="blue"
        ))
    
    return cli


def display_result(result: dict, output_file: Optional[str] = None) -> None:
    """Display agent execution result.
    
    Args:
        result: Result dictionary from agent execution
        output_file: Optional file to save results to
    """
    # Create result panel
    if "error" in result:
        content = f"[red]Error:[/red] {result['error']}"
        border_style = "red"
    else:
        content = result.get('response', 'No response received')
        border_style = "green"
    
    # Add metadata
    metadata = f"[dim]Agent: {result.get('agent_id', 'unknown')} | "
    metadata += f"Time: {result.get('execution_time', 0):.2f}s | "
    metadata += f"Timestamp: {result.get('timestamp', 'N/A')}[/dim]"
    
    panel_content = f"{content}\n\n{metadata}"
    
    # Display result
    panel = Panel(panel_content, title="Agent Response", border_style=border_style)
    console.print(panel)
    
    # Save to file if requested
    if output_file:
        try:
            with open(output_file, 'w') as f:
                f.write(f"Agent Response\n")
                f.write(f"==============\n\n")
                f.write(f"Agent: {result.get('agent_id', 'unknown')}\n")
                f.write(f"Query: {result.get('query', 'N/A')}\n")
                f.write(f"Execution Time: {result.get('execution_time', 0):.2f}s\n")
                f.write(f"Timestamp: {result.get('timestamp', 'N/A')}\n\n")
                f.write(f"Response:\n{content}\n")
                
                if "error" in result:
                    f.write(f"\nError: {result['error']}\n")
            
            console.print(f"\n[dim]Results saved to: {output_file}[/dim]")
            
        except Exception as e:
            console.print(f"[red]Error saving to file: {e}[/red]")


if __name__ == "__main__":
    cli_app = create_cli_app()
    cli_app()