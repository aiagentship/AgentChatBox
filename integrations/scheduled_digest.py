import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, Any, Optional

from services.digest_service import digest_service
from integrations.adapters import integration_manager
from models.database import AsyncSessionLocal


class ScheduledDigestService:
    """Service for sending scheduled digest messages to integrations."""
    
    def __init__(self):
        self.running = False
        self.tasks = []
    
    async def start(self):
        """Start the scheduled digest service."""
        self.running = True
        
        # Schedule daily digest
        daily_task = asyncio.create_task(self._daily_digest_loop())
        self.tasks.append(daily_task)
        
        # Schedule weekly digest (Sunday)
        weekly_task = asyncio.create_task(self._weekly_digest_loop())
        self.tasks.append(weekly_task)
        
        print("Scheduled digest service started")
    
    async def stop(self):
        """Stop the scheduled digest service."""
        self.running = False
        
        for task in self.tasks:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        
        print("Scheduled digest service stopped")
    
    async def _daily_digest_loop(self):
        """Send daily digest at 9 AM."""
        while self.running:
            now = datetime.utcnow()
            
            # Calculate next 9 AM
            target = now.replace(hour=9, minute=0, second=0)
            if target <= now:
                target += timedelta(days=1)
            
            wait_seconds = (target - now).total_seconds()
            await asyncio.sleep(wait_seconds)
            
            await self._send_daily_digest()
    
    async def _weekly_digest_loop(self):
        """Send weekly digest on Sunday at 9 AM."""
        while self.running:
            now = datetime.utcnow()
            
            # Calculate next Sunday 9 AM
            days_until_sunday = (6 - now.weekday()) % 7
            target = now + timedelta(days=days_until_sunday)
            target = target.replace(hour=9, minute=0, second=0)
            
            if target <= now:
                target += timedelta(days=7)
            
            wait_seconds = (target - now).total_seconds()
            await asyncio.sleep(wait_seconds)
            
            await self._send_weekly_digest()
    
    async def _send_daily_digest(self):
        """Send daily digest to configured integrations."""
        async with AsyncSessionLocal() as session:
            try:
                digest = await digest_service.generate_digest(
                    session=session,
                    period=timedelta(days=1),
                )
                
                text = f"""AgentChatBox Daily Digest
                
Messages: {digest['summary']['total_messages']}
Active Channels: {digest['summary']['active_channels']}
Active Agents: {digest['summary']['active_agents']}

Channel Activity:
{self._format_channels(digest.get('channels', {}))}
    
                Generated at: {datetime.utcnow().isoformat()}
                """
                
                # Send to configured integrations
                # This would typically be configured per channel
                for channel, count in digest.get('channels', {}).items():
                    if count > 0:
                        await integration_manager.send_digest(
                            channel=channel,
                            message=text,
                            integrations=["slack", "email"],
                        )
                
                await session.commit()
            except Exception as e:
                print(f"Daily digest error: {e}")
                await session.rollback()
    
    async def _send_weekly_digest(self):
        """Send weekly digest to configured integrations."""
        async with AsyncSessionLocal() as session:
            try:
                digest = await digest_service.generate_digest(
                    session=session,
                    period=timedelta(days=7),
                )
                
                text = f"""AgentChatBox Weekly Digest

Weekly Summary (Last 7 Days)
=============================

Messages: {digest['summary']['total_messages']}
Active Channels: {digest['summary']['active_channels']}
Active Agents: {digest['summary']['active_agents']}

Channel Breakdown:
{self._format_channels(digest.get('channels', {}))}

Top Contributors:
{self._format_agents(digest.get('top_agents', {}))}

Generated at: {datetime.utcnow().isoformat()}
                """
                
                # Send to all configured integrations
                await integration_manager.send_digest(
                    channel="general",
                    message=text,
                    integrations=["slack", "email"],
                )
                
                await session.commit()
            except Exception as e:
                print(f"Weekly digest error: {e}")
                await session.rollback()
    
    def _format_channels(self, channels: Dict[str, int]) -> str:
        """Format channel stats for display."""
        lines = []
        for channel, count in sorted(channels.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"  • {channel}: {count} messages")
        return "\n".join(lines) if lines else "  No activity"
    
    def _format_agents(self, agents: Dict[str, int]) -> str:
        """Format agent stats for display."""
        lines = []
        for agent, count in sorted(agents.items(), key=lambda x: x[1], reverse=True)[:10]:
            lines.append(f"  • {agent}: {count} messages")
        return "\n".join(lines) if lines else "  No activity"


# Global instance
scheduled_digest = ScheduledDigestService()
