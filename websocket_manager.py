from fastapi import WebSocket
from typing import Dict
import logging

# Настройка базового логгера
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, WebSocket] = {}

    async def connect(self, websocket: WebSocket, user_id: int):
        await websocket.accept()
        self.active_connections[user_id] = websocket
    
    def disconnect(self, user_id: int):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
            

    async def send_notification(self, user_id: int, message: str):
        if user_id in self.active_connections:
            websocket = self.active_connections[user_id]
            try:
                await websocket.send_text(message)
            except Exception as e:
                logger.error(f"Error sending WebSocket message to user_id {user_id}: {e}")
        else:
            logger.warning(f"User {user_id} not found in active WebSocket connections for message: '{message}'. Notification NOT sent.")

manager = ConnectionManager() 