import click
import httpx
import json
import os
from typing import Optional
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

console = Console()

API_BASE_URL = os.getenv("AGENTCHAT_API_URL", "http://localhost:8000/api/v1")


@click.group()
@click.version_option(version="1.0.0", prog_name="agentchat")
def cli():
    """AgentChatBox CLI - Messaging and channel management for agents."""
    pass


@cli.command()
@click.option("--channel", "-c", required=True, help="Target channel (sales, legal, ops, finance, hr)")
@click.option("--message", "-m", required=True, help="Message content")
@click.option("--sender", "-s", help="Sending agent name (default: current user)")
@click.option("--action", "-a", multiple=True, help="Actions to trigger (can be used multiple times)")
@click.option("--api-url", help="API base URL")
def send(channel: str, message: str, sender: Optional[str], action: tuple, api_url: str):
    """Send a message to a channel."""
    base_url = api_url or API_BASE_URL
    sender = sender or os.getenv("AGENT_NAME", "cli-user")
    
    payload = {
        "channel": channel,
        "sender": sender,
        "message": message,
    }
    
    if action:
        payload["actions"] = list(action)
    
    try:
        response = httpx.post(
            f"{base_url}/messages/send",
            json=payload,
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()
        
        console.print(Panel(
            f"[green]Message sent successfully![/green]\n"
            f"ID: {data.get('id')}\n"
            f"Channel: {data.get('channel')}\n"
            f"Time: {data.get('timestamp')}",
            title="Success",
            border_style="green",
        ))
    except httpx.HTTPStatusError as e:
        console.print(Panel(
            f"[red]Failed to send message[/red]\n{str(e)}",
            title="Error",
            border_style="red",
        ))
    except Exception as e:
        console.print(Panel(
            f"[red]Connection error[/red]\nMake sure AgentChatBox API is running at {base_url}",
            title="Error",
            border_style="red",
        ))


@cli.command()
@click.option("--channel", "-c", required=True, help="Channel to subscribe to")
@click.option("--agent", "-a", required=True, help="Agent name")
@click.option("--webhook", "-w", help="Webhook URL for push notifications")
@click.option("--api-url", help="API base URL")
def subscribe(channel: str, agent: str, webhook: Optional[str], api_url: str):
    """Subscribe an agent to a channel."""
    base_url = api_url or API_BASE_URL
    
    payload = {
        "channel": channel,
        "agent": agent,
    }
    if webhook:
        payload["webhook_url"] = webhook
    
    try:
        response = httpx.post(
            f"{base_url}/channels/subscribe",
            json=payload,
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()
        
        console.print(Panel(
            f"[green]Subscription created![/green]\n"
            f"Subscription ID: {data.get('subscription_id')}",
            title="Success",
            border_style="green",
        ))
    except httpx.HTTPStatusError as e:
        console.print(Panel(
            f"[red]Failed to subscribe[/red]\n{str(e)}",
            title="Error",
            border_style="red",
        ))
    except Exception as e:
        console.print(Panel(
            f"[red]Connection error[/red]\nMake sure AgentChatBox API is running",
            title="Error",
            border_style="red",
        ))


@cli.command()
@click.option("--channel", "-c", required=True, help="Channel to unsubscribe from")
@click.option("--agent", "-a", required=True, help="Agent name")
@click.option("--api-url", help="API base URL")
def unsubscribe(channel: str, agent: str, api_url: str):
    """Unsubscribe an agent from a channel."""
    base_url = api_url or API_BASE_URL
    
    payload = {
        "channel": channel,
        "agent": agent,
    }
    
    try:
        response = httpx.post(
            f"{base_url}/channels/unsubscribe",
            json=payload,
            timeout=10.0,
        )
        response.raise_for_status()
        
        console.print(Panel(
            f"[green]Unsubscribed from {channel}[/green]",
            title="Success",
            border_style="green",
        ))
    except httpx.HTTPStatusError as e:
        console.print(Panel(
            f"[red]Failed to unsubscribe[/red]\n{str(e)}",
            title="Error",
            border_style="red",
        ))
    except Exception as e:
        console.print(Panel(
            f"[red]Connection error[/red]",
            title="Error",
            border_style="red",
        ))


@cli.command()
@click.option("--channel", "-c", help="Filter by channel")
@click.option("--limit", "-l", default=20, help="Number of messages to show")
@click.option("--api-url", help="API base URL")
def tail(channel: Optional[str], limit: int, api_url: str):
    """Stream messages from channels (live tail)."""
    base_url = api_url or API_BASE_URL
    
    target = channel or "all"
    console.print(f"[dim]Tailing messages from: {target} (Press Ctrl+C to stop)[/dim]")
    
    # For demo, just show recent messages
    try:
        if channel:
            response = httpx.get(
                f"{base_url}/channels/{channel}/subscribers",
                timeout=10.0,
            )
            if response.status_code == 200:
                console.print(f"[dim]Connected to channel: {channel}[/dim]")
        console.print("[dim](Live tail - using websocket in production)[/dim]")
    except KeyboardInterrupt:
        console.print("\n[dim]Stopped.[/dim]")


@cli.command()
@click.option("--channel", "-c", help="Get digest for specific channel")
@click.option("--days", "-d", default=7, help="Time period in days")
@click.option("--slack", is_flag=True, help="Format for Slack")
@click.option("--api-url", help="API base URL")
def digest(channel: Optional[str], days: int, slack: bool, api_url: str):
    """Get message digest and statistics."""
    base_url = api_url or API_BASE_URL
    
    try:
        if channel:
            response = httpx.get(
                f"{base_url}/digest/channel/{channel}",
                params={"period_days": days},
                timeout=10.0,
            )
        elif slack:
            response = httpx.get(
                f"{base_url}/digest/slack",
                params={"period_days": days},
                timeout=10.0,
            )
            if response.status_code == 200:
                console.print(response.json().get("text", ""))
                return
        else:
            response = httpx.get(
                f"{base_url}/digest/",
                params={"period_days": days},
                timeout=10.0,
            )
        
        response.raise_for_status()
        data = response.json()
        
        # Display digest
        table = Table(title=f"Digest (Last {days} days)")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="magenta")
        
        summary = data.get("summary", {})
        table.add_row("Total Messages", str(summary.get("total_messages", 0)))
        table.add_row("Active Channels", str(summary.get("active_channels", 0)))
        table.add_row("Active Agents", str(summary.get("active_agents", 0)))
        
        console.print(table)
        
        if "channels" in data:
            channel_table = Table(title="Channel Activity")
            channel_table.add_column("Channel", style="cyan")
            channel_table.add_column("Messages", style="green")
            
            for ch, count in sorted(data["channels"].items(), key=lambda x: x[1], reverse=True):
                channel_table.add_row(ch, str(count))
            
            console.print(channel_table)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


@cli.command()
def version():
    """Show version information."""
    console.print("[cyan]AgentChatBox CLI v1.0.0[/cyan]")
    console.print("[dim]Headless collaboration platform for autonomous agents[/dim]")


if __name__ == "__main__":
    cli()
