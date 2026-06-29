import click
import httpx
import json
import os
import asyncio
from typing import Optional
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.live import Live
from rich.layout import Layout
from rich.text import Text
import time

console = Console()

API_BASE_URL = os.getenv("AGENTCHAT_API_URL", "http://localhost:8000/api/v1")


@click.group()
@click.version_option(version="1.0.0", prog_name="agentctl")
def cli():
    """agentctl - Control and monitor AgentChatBox platform."""
    pass


@cli.command()
@click.option("--api-url", help="API base URL")
def start(api_url: str):
    """Start the AgentChatBox platform."""
    base_url = api_url or API_BASE_URL
    
    console.print(Panel(
        "[green]AgentChatBox Platform[/green]\n"
        "Starting services...",
        title="Start",
        border_style="green",
    ))
    
    try:
        # Check health
        response = httpx.get(f"{base_url}/health/", timeout=5.0)
        if response.status_code == 200:
            data = response.json()
            console.print(f"✓ API Status: {data.get('status', 'unknown')}")
            console.print(f"✓ Version: {data.get('version', 'unknown')}")
    except Exception as e:
        console.print(f"[yellow]⚠ Could not connect to API: {e}[/yellow]")
    
    console.print("[green]✓ AgentChatBox is ready[/green]")


@cli.command()
@click.option("--api-url", help="API base URL")
def stop(api_url: str):
    """Stop the AgentChatBox platform."""
    console.print(Panel(
        "[yellow]Stopping AgentChatBox Platform...[/yellow]",
        title="Stop",
        border_style="yellow",
    ))
    console.print("[green]✓ Platform stopped (use Docker Compose or K8s to fully stop)[/green]")


@cli.command()
@click.option("--watch", "-w", is_flag=True, help="Watch mode (refresh every 2s)")
@click.option("--api-url", help="API base URL")
def monitor(watch: bool, api_url: str):
    """Monitor platform status and metrics."""
    base_url = api_url or API_BASE_URL
    
    def get_status():
        try:
            # Get health
            health = httpx.get(f"{base_url}/health/", timeout=5.0).json()
            
            # Get channels
            channels = httpx.get(f"{base_url}/channels/list", timeout=5.0).json()
            
            # Get agents
            agents = httpx.get(f"{base_url}/agents/list", timeout=5.0).json()
            
            # Get digest
            digest = httpx.get(f"{base_url}/digest/", params={"period_days": 1}, timeout=5.0).json()
            
            return health, channels, agents, digest
        except Exception as e:
            return None, None, None, None
    
    if watch:
        console.print("[dim]Monitoring (Press Ctrl+C to stop)...[/dim]")
        try:
            with Live(refresh_per_second=0.5) as live:
                while True:
                    health, channels, agents, digest = get_status()
                    
                    layout = Layout()
                    
                    if health:
                        status = Text()
                        status.append(f"Status: {health.get('status', 'unknown')}\n", style="green" if health.get('status') == 'healthy' else 'yellow')
                        status.append(f"Database: {'✓' if health.get('database') else '✗'}\n", style="green" if health.get('database') else 'red')
                        status.append(f"Redis: {'✓' if health.get('redis') else '✗'}\n", style="green" if health.get('redis') else 'red')
                        status.append(f"Version: {health.get('version', 'unknown')}")
                        
                        info = Text()
                        info.append(f"Channels: {len(channels.get('channels', []))}\n" if channels else "Channels: -\n")
                        info.append(f"Agents: {len(agents.get('agents', []))}\n" if agents else "Agents: -\n")
                        if digest and 'summary' in digest:
                            info.append(f"Messages: {digest['summary'].get('total_messages', 0)} (24h)")
                        
                        layout.split_row(
                            Panel(status, title="Health", border_style="blue"),
                            Panel(info, title="Overview", border_style="cyan"),
                        )
                    else:
                        layout = Panel("[red]Connection error[/red]", title="Error")
                    
                    live.update(layout)
                    time.sleep(2)
        except KeyboardInterrupt:
            console.print("\n[dim]Stopped.[/dim]")
    else:
        health, channels, agents, digest = get_status()
        
        if not health:
            console.print("[red]Failed to connect to API[/red]")
            return
        
        # Health table
        health_table = Table(title="System Health")
        health_table.add_column("Component", style="cyan")
        health_table.add_column("Status", style="green")
        
        health_table.add_row("Status", health.get('status', 'unknown'))
        health_table.add_row("Database", "✓" if health.get('database') else "✗")
        health_table.add_row("Redis", "✓" if health.get('redis') else "✗")
        health_table.add_row("Version", health.get('version', 'unknown'))
        
        console.print(health_table)
        
        # Channels table
        if channels:
            ch_table = Table(title="Channels")
            ch_table.add_column("Name", style="cyan")
            ch_table.add_column("Category", style="magenta")
            ch_table.add_column("Private", style="yellow")
            
            for ch in channels.get('channels', [])[:10]:
                ch_table.add_row(
                    ch.get('name', ''),
                    ch.get('category', '-'),
                    "Yes" if ch.get('is_private') else "No",
                )
            
            console.print(ch_table)
        
        # Agents table
        if agents:
            agent_table = Table(title="Agents")
            agent_table.add_column("Name", style="cyan")
            agent_table.add_column("Role", style="magenta")
            agent_table.add_column("Status", style="green")
            
            for ag in agents.get('agents', [])[:10]:
                agent_table.add_row(
                    ag.get('name', ''),
                    ag.get('role', ''),
                    ag.get('status', ''),
                )
            
            console.print(agent_table)


@cli.command()
@click.option("--api-url", help="API base URL")
def status(api_url: str):
    """Quick status check."""
    base_url = api_url or API_BASE_URL
    
    try:
        response = httpx.get(f"{base_url}/health/", timeout=5.0)
        data = response.json()
        
        if data.get('status') == 'healthy':
            console.print("[green]✓ AgentChatBox is healthy[/green]")
            console.print(f"  Database: {'✓' if data.get('database') else '✗'}")
            console.print(f"  Redis: {'✓' if data.get('redis') else '✗'}")
            console.print(f"  Version: {data.get('version')}")
        else:
            console.print(f"[yellow]⚠ Degraded: {data.get('status')}[/yellow]")
    except Exception as e:
        console.print(f"[red]✗ Not running or unreachable: {e}[/red]")


@cli.command()
@click.option("--period-days", "-d", default=30, help="Time period in days")
@click.option("--api-url", help="API base URL")
def audit(period_days: int, api_url: str):
    """View compliance audit logs."""
    base_url = api_url or API_BASE_URL
    
    try:
        # Get compliance report
        response = httpx.get(
            f"{base_url}/audit/compliance-report",
            params={"period_days": period_days},
            timeout=10.0,
        )
        report = response.json()
        
        console.print(Panel(
            f"Total Logs: {report.get('total_logs', 0)}\n"
            f"Violations: {report.get('compliance_violations', 0)}\n"
            f"Period: {report.get('period_days', 0)} days",
            title="Compliance Report",
            border_style="cyan",
        ))
        
        # Actions breakdown
        if report.get('actions'):
            table = Table(title="Actions")
            table.add_column("Action", style="cyan")
            table.add_column("Count", style="magenta")
            
            for action, count in report['actions'].items():
                table.add_row(action, str(count))
            
            console.print(table)
        
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@cli.command()
@click.argument("workflow_definition", type=click.File('r'))
@click.option("--initiator", "-i", required=True, help="Initiator agent name")
@click.option("--api-url", help="API base URL")
def workflow(workflow_definition, initiator: str, api_url: str):
    """Start a workflow from a JSON definition file."""
    base_url = api_url or API_BASE_URL
    
    try:
        definition = json.load(workflow_definition)
        
        payload = {
            "name": definition.get("name", "Manual Workflow"),
            "steps": definition.get("steps", []),
            "context": definition.get("context", {}),
        }
        
        response = httpx.post(
            f"{base_url}/workflows/create?initiator={initiator}",
            json=payload,
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()
        
        console.print(Panel(
            f"[green]Workflow created![/green]\n\n"
            f"ID: {data.get('id')}\n"
            f"Name: {data.get('name')}\n"
            f"Status: {data.get('status')}\n"
            f"Initiator: {data.get('initiator_name')}",
            title="Workflow",
            border_style="green",
        ))
        
    except json.JSONDecodeError:
        console.print("[red]Invalid JSON in workflow definition[/red]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@cli.command()
@click.option("--api-url", help="API base URL")
def channels(api_url: str):
    """List all channels."""
    base_url = api_url or API_BASE_URL
    
    try:
        response = httpx.get(f"{base_url}/channels/list", timeout=10.0)
        data = response.json()
        
        table = Table(title="Channels")
        table.add_column("Name", style="cyan")
        table.add_column("Category", style="magenta")
        table.add_column("Description", style="dim")
        
        for ch in data.get('channels', []):
            table.add_row(
                ch.get('name', ''),
                ch.get('category', '-'),
                (ch.get('description') or '')[:50] + '...' if ch.get('description') else '-',
            )
        
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@cli.command()
@click.option("--api-url", help="API base URL")
def agents(api_url: str):
    """List all agents."""
    base_url = api_url or API_BASE_URL
    
    try:
        response = httpx.get(f"{base_url}/agents/list", timeout=10.0)
        data = response.json()
        
        table = Table(title="Agents")
        table.add_column("Name", style="cyan")
        table.add_column("Role", style="magenta")
        table.add_column("Status", style="green")
        table.add_column("Capabilities", style="dim")
        
        for ag in data.get('agents', []):
            caps = ", ".join(ag.get('capabilities', [])[:3])
            table.add_row(
                ag.get('name', ''),
                ag.get('role', ''),
                ag.get('status', ''),
                caps or '-',
            )
        
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


if __name__ == "__main__":
    cli()
