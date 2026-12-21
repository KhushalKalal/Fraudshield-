# app/api/websocket.py (add this simple test endpoint)
from fastapi import WebSocket, WebSocketDisconnect, APIRouter
from typing import List
import asyncio
import json
import logging
from datetime import datetime

router = APIRouter()
logger = logging.getLogger(__name__)

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"✅ WebSocket connected. Total: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(f"❌ WebSocket disconnected. Total: {len(self.active_connections)}")
    
    async def send_personal_message(self, message: dict, websocket: WebSocket):
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            self.disconnect(websocket)
    
    async def broadcast(self, message: dict):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Broadcast error: {e}")
                disconnected.append(connection)
        
        for connection in disconnected:
            self.disconnect(connection)

manager = ConnectionManager()

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Send welcome message
        await manager.send_personal_message({
            'type': 'connected',
            'message': 'Connected to fraud detection server',
            'timestamp': datetime.now().isoformat()
        }, websocket)
        
        while True:
            # Wait for messages from client with timeout
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                message = json.loads(data)
                logger.info(f"Received message: {message}")
                
                # Handle different message types
                if message['type'] == 'ping':
                    await manager.send_personal_message({
                        'type': 'pong',
                        'timestamp': datetime.now().isoformat()
                    }, websocket)
                
                elif message['type'] == 'subscribe':
                    await manager.send_personal_message({
                        'type': 'subscribed',
                        'channels': message.get('channels', []),
                        'timestamp': datetime.now().isoformat()
                    }, websocket)
                    
            except asyncio.TimeoutError:
                # Send heartbeat to keep connection alive
                try:
                    await websocket.send_json({'type': 'heartbeat', 'timestamp': datetime.now().isoformat()})
                except:
                    break
            except WebSocketDisconnect:
                logger.info("WebSocket disconnected normally")
                break
            except Exception as e:
                logger.error(f"Error in WebSocket loop: {e}")
                break
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)

@router.get("/ws-test")
async def websocket_test():
    """Test endpoint to check if WebSocket is configured"""
    return {
        "status": "WebSocket endpoint is available",
        "websocket_url": "ws://localhost:8000/ws",
        "instructions": "Connect to ws://localhost:8000/ws using a WebSocket client"
    }

async def notify_fraud_detected(transaction: dict):
    """Broadcast fraud alert to all connected clients"""
    try:
        await manager.broadcast({
            'type': 'fraud_alert',
            'data': {
                'transaction_id': transaction.get('transaction_id'),
                'amount': transaction.get('amount'),
                'merchant': transaction.get('merchant_name'),
                'risk_level': transaction.get('risk_level'),
                'timestamp': datetime.now().isoformat()
            }
        })
        logger.info(f"Broadcast fraud alert for transaction {transaction.get('transaction_id')}")
    except Exception as e:
        logger.error(f"Error broadcasting fraud alert: {e}")