"""WebSocket connection manager for real-time incident and execution updates."""

from typing import Any, Dict, List
from fastapi import WebSocket

from app.utils.logger import logger


class ConnectionManager:
    """Manages active WebSocket connections and broadcasts JSON events."""

    def __init__(self) -> None:
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket, already_accepted: bool = False) -> None:
        if not already_accepted:
            await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(
            "WebSocket client connected",
            extra={"extra_data": {"active_connections": len(self.active_connections)}},
        )

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(
                "WebSocket client disconnected",
                extra={"extra_data": {"active_connections": len(self.active_connections)}},
            )

    async def broadcast(self, event: str, data: Dict[str, Any]) -> None:
        """Broadcast an event payload to all connected frontend clients."""
        if not self.active_connections:
            return

        payload = {"event": event, "data": data}
        stale_connections: List[WebSocket] = []

        for connection in list(self.active_connections):
            try:
                await connection.send_json(payload)
            except Exception as exc:
                logger.warning(
                    "Failed to send WebSocket message; removing client",
                    extra={"extra_data": {"error": str(exc), "event": event}},
                )
                stale_connections.append(connection)

        for conn in stale_connections:
            self.disconnect(conn)


manager = ConnectionManager()
