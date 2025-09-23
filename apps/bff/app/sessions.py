import time
import hashlib
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import structlog
from .ddb import DynamoDBClient
from .cache import CacheClient

logger = structlog.get_logger()


class SessionManager:
    def __init__(self, ddb_client: DynamoDBClient, cache_client: CacheClient):
        self.ddb = ddb_client
        self.cache = cache_client
        self.max_active_devices_per_user = 1
    
    def create_session(self, user_sub: str, device_id: str) -> str:
        """
        Create a new session for user and device.
        Revokes any existing sessions for the user.
        """
        # Generate session ID
        session_id = self._generate_session_id(user_sub, device_id)
        
        # Revoke existing sessions for this user
        self._revoke_user_sessions(user_sub)
        
        # Create new session
        session_data = {
            "PK": f"USER#{user_sub}",
            "SK": f"SESSION#{session_id}",
            "device_id": device_id,
            "status": "active",
            "created_at": datetime.utcnow().isoformat(),
            "ttl": int((datetime.utcnow() + timedelta(days=30)).timestamp())
        }
        
        # Store in DynamoDB
        self.ddb.put_item(session_data)
        
        # Cache session info
        cache_key = f"session:{session_id}"
        self.cache.set(cache_key, {
            "user_sub": user_sub,
            "device_id": device_id,
            "status": "active"
        }, ttl=30 * 24 * 60 * 60)  # 30 days
        
        logger.info("Session created", 
                   user_sub=user_sub, 
                   device_id=device_id, 
                   session_id=session_id)
        
        return session_id
    
    def validate_session(self, user_sub: str, device_id: str, session_id: str) -> bool:
        """
        Validate that the session is active and belongs to the user/device
        """
        try:
            # Check cache first
            cache_key = f"session:{session_id}"
            cached_session = self.cache.get(cache_key)
            
            if cached_session:
                if (cached_session.get("user_sub") == user_sub and 
                    cached_session.get("device_id") == device_id and
                    cached_session.get("status") == "active"):
                    return True
            
            # Check DynamoDB
            session_data = self.ddb.get_item(
                f"USER#{user_sub}",
                f"SESSION#{session_id}"
            )
            
            if not session_data:
                logger.warning("Session not found", 
                             user_sub=user_sub, 
                             session_id=session_id)
                return False
            
            if (session_data.get("device_id") != device_id or 
                session_data.get("status") != "active"):
                logger.warning("Invalid session", 
                             user_sub=user_sub, 
                             device_id=device_id,
                             session_id=session_id)
                return False
            
            # Update cache
            self.cache.set(cache_key, {
                "user_sub": user_sub,
                "device_id": device_id,
                "status": "active"
            }, ttl=30 * 24 * 60 * 60)
            
            return True
            
        except Exception as e:
            logger.error("Session validation error", 
                        user_sub=user_sub, 
                        session_id=session_id, 
                        error=str(e))
            return False
    
    def revoke_session(self, session_id: str) -> bool:
        """
        Revoke a specific session
        """
        try:
            # Get session data
            session_data = self.ddb.query_by_gsi(
                "GSI1", 
                f"SESSION#{session_id}"
            )
            
            if not session_data:
                return False
            
            # Update status to revoked
            for item in session_data:
                self.ddb.update_item(
                    item["PK"],
                    item["SK"],
                    {"status": "revoked"}
                )
            
            # Remove from cache
            cache_key = f"session:{session_id}"
            self.cache.delete(cache_key)
            
            logger.info("Session revoked", session_id=session_id)
            return True
            
        except Exception as e:
            logger.error("Session revocation error", 
                        session_id=session_id, 
                        error=str(e))
            return False
    
    def _revoke_user_sessions(self, user_sub: str):
        """
        Revoke all active sessions for a user
        """
        try:
            # Query all sessions for user
            sessions = self.ddb.query(
                f"USER#{user_sub}",
                "begins_with(SK, 'SESSION#')"
            )
            
            for session in sessions:
                if session.get("status") == "active":
                    # Update status
                    self.ddb.update_item(
                        session["PK"],
                        session["SK"],
                        {"status": "revoked"}
                    )
                    
                    # Remove from cache
                    session_id = session["SK"].replace("SESSION#", "")
                    cache_key = f"session:{session_id}"
                    self.cache.delete(cache_key)
            
            logger.info("User sessions revoked", user_sub=user_sub)
            
        except Exception as e:
            logger.error("User session revocation error", 
                        user_sub=user_sub, 
                        error=str(e))
    
    def _generate_session_id(self, user_sub: str, device_id: str) -> str:
        """
        Generate a unique session ID
        """
        timestamp = str(int(time.time() * 1000))
        data = f"{user_sub}:{device_id}:{timestamp}"
        return hashlib.sha256(data.encode()).hexdigest()[:32]














