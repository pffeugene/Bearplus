"""Redis storage for alerts queue and real-time notifications."""

import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Union
from enum import Enum


logger = logging.getLogger(__name__)


class AlertPriority(Enum):
    """Alert priority levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RedisStorage:
    """Redis-based storage for alerts queue and real-time notifications."""
    
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        """Initialize Redis storage.
        
        Args:
            redis_url: Redis connection URL
        """
        self.redis_url = redis_url
        self.client = None
        self._init_client()
    
    def _init_client(self) -> None:
        """Initialize Redis client."""
        try:
            import redis.asyncio as redis
            
            # Parse URL components
            from urllib.parse import urlparse
            parsed = urlparse(self.redis_url)
            
            # Create Redis connection
            self.client = redis.Redis(
                host=parsed.hostname or 'localhost',
                port=parsed.port or 6379,
                db=int(parsed.path[1:]) if parsed.path and len(parsed.path) > 1 else 0,
                password=parsed.password,
                decode_responses=True,
                socket_keepalive=True,
                socket_keepalive_options={},
            )
            
            # Test connection
            self.client.ping()
            
            logger.info(f"Redis client initialized: {self.redis_url}")
            
        except ImportError:
            logger.error("Redis client not installed. Run: pip install redis")
            raise
        except Exception as e:
            logger.error(f"Failed to initialize Redis client: {e}")
            raise
    
    async def add_alert(
        self,
        alert_id: str,
        alert_type: str,
        title: str,
        message: str,
        priority: AlertPriority = AlertPriority.MEDIUM,
        metadata: Optional[Dict[str, Any]] = None,
        ttl_seconds: Optional[int] = None,
    ) -> bool:
        """Add an alert to the queue.
        
        Args:
            alert_id: Unique alert identifier
            alert_type: Type of alert (test_failure, execution_error, etc.)
            title: Alert title
            message: Alert message
            priority: Alert priority
            metadata: Additional metadata
            ttl_seconds: Time to live for the alert
            
        Returns:
            True if added successfully
        """
        try:
            if not self.client:
                logger.error("Redis client not initialized")
                return False
            
            alert_data = {
                'alert_id': alert_id,
                'alert_type': alert_type,
                'title': title,
                'message': message,
                'priority': priority.value,
                'timestamp': datetime.utcnow().isoformat(),
                'status': 'active',
                'metadata': metadata or {},
            }
            
            # Store alert in sorted set with timestamp as score
            alert_key = f"alert:{alert_id}"
            await self.client.setex(
                alert_key,
                ttl_seconds or 86400,  # Default 24 hours
                json.dumps(alert_data, default=str)
            )
            
            # Add to queue for processing
            queue_key = f"qa_alerts:{priority.value}"
            await self.client.zadd(
                queue_key,
                {alert_id: datetime.utcnow().timestamp()}
            )
            
            # Add to general alerts list
            await self.client.lpush("qa_alerts", alert_id)
            
            logger.info(f"Added alert: {alert_id} (priority: {priority.value})")
            return True
            
        except Exception as e:
            logger.error(f"Error adding alert {alert_id}: {e}")
            return False
    
    async def get_active_alerts(
        self,
        priority: Optional[AlertPriority] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get active alerts from the queue.
        
        Args:
            priority: Optional priority filter
            limit: Maximum number of alerts to return
            
        Returns:
            List of active alerts
        """
        try:
            if not self.client:
                logger.error("Redis client not initialized")
                return []
            
            alerts = []
            
            if priority:
                # Get alerts from specific priority queue
                queue_key = f"qa_alerts:{priority.value}"
                alert_ids = await self.client.zrevrange(queue_key, 0, limit - 1)
            else:
                # Get all alerts from general list
                alert_ids = await self.client.lrange("qa_alerts", 0, limit - 1)
            
            # Retrieve alert details
            for alert_id in alert_ids:
                alert_key = f"alert:{alert_id}"
                alert_data = await self.client.get(alert_key)
                
                if alert_data:
                    try:
                        alert = json.loads(alert_data)
                        if alert.get('status') == 'active':
                            alerts.append(alert)
                    except json.JSONDecodeError:
                        logger.warning(f"Failed to parse alert data for {alert_id}")
            
            logger.info(f"Retrieved {len(alerts)} active alerts")
            return alerts
            
        except Exception as e:
            logger.error(f"Error getting active alerts: {e}")
            return []
    
    async def acknowledge_alert(self, alert_id: str, user_id: Optional[str] = None) -> bool:
        """Acknowledge an alert.
        
        Args:
            alert_id: Alert identifier to acknowledge
            user_id: User acknowledging the alert
            
        Returns:
            True if acknowledged successfully
        """
        try:
            if not self.client:
                logger.error("Redis client not initialized")
                return False
            
            alert_key = f"alert:{alert_id}"
            alert_data = await self.client.get(alert_key)
            
            if not alert_data:
                logger.warning(f"Alert not found: {alert_id}")
                return False
            
            alert = json.loads(alert_data)
            alert['status'] = 'acknowledged'
            alert['acknowledged_at'] = datetime.utcnow().isoformat()
            if user_id:
                alert['acknowledged_by'] = user_id
            
            # Update alert
            await self.client.setex(alert_key, 86400, json.dumps(alert, default=str))
            
            # Remove from priority queues
            for priority in AlertPriority:
                queue_key = f"qa_alerts:{priority.value}"
                await self.client.zrem(queue_key, alert_id)
            
            logger.info(f"Acknowledged alert: {alert_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error acknowledging alert {alert_id}: {e}")
            return False
    
    async def get_alert_stats(self) -> Dict[str, Any]:
        """Get alert statistics.
        
        Returns:
            Alert statistics
        """
        try:
            if not self.client:
                logger.error("Redis client not initialized")
                return {}
            
            stats = {}
            
            # Count by priority
            for priority in AlertPriority:
                queue_key = f"qa_alerts:{priority.value}"
                count = await self.client.zcard(queue_key)
                stats[f"{priority.value}_alerts"] = count
            
            # Total active alerts
            total_active = sum(stats.values())
            stats['total_active'] = total_active
            
            # Recent alerts (last 24 hours)
            yesterday = datetime.utcnow().timestamp() - 86400
            recent_count = 0
            
            for priority in AlertPriority:
                queue_key = f"qa_alerts:{priority.value}"
                recent_ids = await self.client.zrangebyscore(queue_key, yesterday, float('inf'))
                recent_count += len(recent_ids)
            
            stats['recent_24h'] = recent_count
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting alert stats: {e}")
            return {}
    
    async def add_test_execution_notification(
        self,
        test_id: str,
        execution_id: str,
        status: str,
        duration_ms: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Add a test execution notification.
        
        Args:
            test_id: Test identifier
            execution_id: Execution identifier
            status: Execution status
            duration_ms: Execution duration
            metadata: Additional metadata
            
        Returns:
            True if notification added successfully
        """
        try:
            notification_data = {
                'type': 'test_execution',
                'test_id': test_id,
                'execution_id': execution_id,
                'status': status,
                'duration_ms': duration_ms,
                'timestamp': datetime.utcnow().isoformat(),
                'metadata': metadata or {},
            }
            
            # Add to test execution channel
            channel_key = f"test_executions:{test_id}"
            await self.client.lpush(
                channel_key,
                json.dumps(notification_data, default=str)
            )
            
            # Trim channel to keep only recent 100 notifications
            await self.client.ltrim(channel_key, 0, 99)
            
            # Publish to general channel
            await self.client.publish(
                "qa_notifications",
                json.dumps(notification_data, default=str)
            )
            
            logger.info(f"Added test execution notification: {test_id} - {status}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding test execution notification: {e}")
            return False
    
    async def get_test_execution_history(
        self,
        test_id: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Get test execution history.
        
        Args:
            test_id: Test identifier
            limit: Maximum number of records to return
            
        Returns:
            List of execution history records
        """
        try:
            if not self.client:
                logger.error("Redis client not initialized")
                return []
            
            channel_key = f"test_executions:{test_id}"
            notifications = await self.client.lrange(channel_key, 0, limit - 1)
            
            history = []
            for notification in notifications:
                try:
                    history.append(json.loads(notification))
                except json.JSONDecodeError:
                    logger.warning(f"Failed to parse notification: {notification}")
            
            # Reverse to get chronological order
            history.reverse()
            
            logger.info(f"Retrieved {len(history)} execution history records for {test_id}")
            return history
            
        except Exception as e:
            logger.error(f"Error getting test execution history: {e}")
            return []
    
    async def cleanup_expired_alerts(self) -> int:
        """Clean up expired alerts.
        
        Returns:
            Number of alerts cleaned up
        """
        try:
            if not self.client:
                logger.error("Redis client not initialized")
                return 0
            
            cleaned_count = 0
            
            # Get all alert keys
            alert_keys = await self.client.keys("alert:*")
            
            for alert_key in alert_keys:
                alert_data = await self.client.get(alert_key)
                if alert_data:
                    try:
                        alert = json.loads(alert_data)
                        # Mark as expired if older than 7 days
                        alert_time = datetime.fromisoformat(alert.get('timestamp', ''))
                        if (datetime.utcnow() - alert_time).days > 7:
                            alert_id = alert_key.split(':')[-1]
                            
                            # Remove from priority queues
                            for priority in AlertPriority:
                                queue_key = f"qa_alerts:{priority.value}"
                                await self.client.zrem(queue_key, alert_id)
                            
                            # Delete alert
                            await self.client.delete(alert_key)
                            cleaned_count += 1
                            
                    except (json.JSONDecodeError, ValueError, IndexError) as e:
                        logger.warning(f"Error processing alert {alert_key}: {e}")
            
            if cleaned_count > 0:
                logger.info(f"Cleaned up {cleaned_count} expired alerts")
            
            return cleaned_count
            
        except Exception as e:
            logger.error(f"Error cleaning up expired alerts: {e}")
            return 0