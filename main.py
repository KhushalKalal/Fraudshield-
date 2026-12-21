# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.endpoints import router as api_router
from app.api.ml_endpoints import router as ml_router
from app.api.html_endpoints import router as html_router
from app.api.dashboard_api import router as dashboard_router
from app.api.websocket import router as websocket_router
from app.api.notifications import router as notifications_router
from app.api.pdf_upload import router as pdf_router
import logging
from datetime import datetime
from app.api.advanced_predict import router as advanced_router

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Fraud Detection System - India",
    description="AI-powered fraud detection for Indian digital payments",
    version="2.0.0"
)

# Allow frontend to connect - UPDATED CORS CONFIGURATION
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
    expose_headers=["*"],  # Exposes all headers
)

# Include all routers
app.include_router(api_router, prefix="/api/v1")           # Rule-based endpoints
app.include_router(ml_router, prefix="/api/v1")            # ML endpoints
app.include_router(dashboard_router, prefix="/api/v1")     # Dashboard API endpoints
app.include_router(notifications_router, prefix="/api/v1") # Notification endpoints
app.include_router(pdf_router, prefix="/api/v1")           # PDF upload endpoints
app.include_router(html_router)                             # HTML pages
app.include_router(websocket_router)                        # WebSocket for real-time
app.include_router(advanced_router, prefix="/api/v1")

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "ml_model_loaded": True,
        "timestamp": datetime.now().isoformat()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001, reload=True)