# app/api/html_endpoints.py
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import os

router = APIRouter(tags=["web"])

# Get the absolute path to the templates directory
current_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates_dir = os.path.join(current_dir, "templates")

# Create templates object
templates = Jinja2Templates(directory=templates_dir)

@router.get("/dashboard", response_class=HTMLResponse)
async def get_dashboard(request: Request):
    """Serve the dashboard HTML"""
    try:
        return templates.TemplateResponse(
            "dashboard.html", 
            {"request": request}
        )
    except Exception as e:
        return HTMLResponse(
            content=f"<h1>Error loading dashboard</h1><p>{str(e)}</p>",
            status_code=500
        )

@router.get("/", response_class=HTMLResponse)
async def get_home():
    """Serve the home page"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Fraud Detection System</title>
        <style>
            body { 
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
                text-align: center; 
                padding: 50px; 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                color: white; 
                margin: 0;
                height: 100vh;
                display: flex;
                flex-direction: column;
                justify-content: center;
                align-items: center;
            }
            h1 { font-size: 3em; margin-bottom: 20px; }
            p { font-size: 1.2em; margin-bottom: 30px; opacity: 0.9; }
            a { 
                display: inline-block; 
                padding: 15px 30px; 
                background: white; 
                color: #667eea; 
                text-decoration: none; 
                border-radius: 5px;
                font-weight: bold;
                transition: transform 0.3s;
            }
            a:hover {
                transform: translateY(-2px);
                box-shadow: 0 5px 20px rgba(0,0,0,0.2);
            }
        </style>
    </head>
    <body>
        <h1>🛡️ Fraud Detection System - India</h1>
        <p>AI-powered fraud detection for Indian digital payments</p>
        <a href="/dashboard">🚀 Go to Dashboard</a>
    </body>
    </html>
    """
@router.get("/ws-test", response_class=HTMLResponse)
async def get_ws_test(request: Request):
    """WebSocket test page"""
    try:
        return templates.TemplateResponse("ws_test.html", {"request": request})
    except Exception as e:
        return HTMLResponse(content=f"<h1>Error</h1><p>{str(e)}</p>")
    return HTMLResponse(content=html_content, status_code=200)
@router.get("/working-dashboard", response_class=HTMLResponse)
async def get_working_dashboard(request: Request):
    """Serve a simple working dashboard"""
    try:
        return templates.TemplateResponse(
            "working_dashboard.html", 
            {"request": request}
        )
    except Exception as e:
     return HTMLResponse(content=f"<h1>Error</h1><p>{str(e)}</p>")
@router.get("/debug", response_class=HTMLResponse)
async def get_debug(request: Request):
    """Debug page to test API connections"""
    try:
        return templates.TemplateResponse("debug.html", {"request": request})
    except Exception as e:
        return HTMLResponse(f"<h1>Error</h1><p>{str(e)}</p>")
        # Replace the end of html_endpoints.py with this:

@router.get("/", response_class=HTMLResponse)
async def get_home():
    """Serve the home page"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Fraud Detection System</title>
        <style>
            body { 
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
                text-align: center; 
                padding: 50px; 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                color: white; 
                margin: 0;
                height: 100vh;
                display: flex;
                flex-direction: column;
                justify-content: center;
                align-items: center;
            }
            h1 { font-size: 3em; margin-bottom: 20px; }
            p { font-size: 1.2em; margin-bottom: 30px; opacity: 0.9; }
            a { 
                display: inline-block; 
                padding: 15px 30px; 
                background: white; 
                color: #667eea; 
                text-decoration: none; 
                border-radius: 5px;
                font-weight: bold;
                transition: transform 0.3s;
            }
            a:hover {
                transform: translateY(-2px);
                box-shadow: 0 5px 20px rgba(0,0,0,0.2);
            }
        </style>
    </head>
    <body>
        <h1>🛡️ Fraud Detection System - India</h1>
        <p>AI-powered fraud detection for Indian digital payments</p>
        <a href="/dashboard">🚀 Go to Dashboard</a>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content, status_code=200)

@router.get("/ws-test", response_class=HTMLResponse)
async def get_ws_test(request: Request):
    """WebSocket test page"""
    try:
        return templates.TemplateResponse("ws_test.html", {"request": request})
    except Exception as e:
        return HTMLResponse(content=f"<h1>Error</h1><p>{str(e)}</p>")

@router.get("/working-dashboard", response_class=HTMLResponse)
async def get_working_dashboard(request: Request):
    """Serve a simple working dashboard"""
    try:
        return templates.TemplateResponse(
            "working_dashboard.html", 
            {"request": request}
        )
    except Exception as e:
        return HTMLResponse(content=f"<h1>Error</h1><p>{str(e)}</p>")

@router.get("/debug", response_class=HTMLResponse)
async def get_debug(request: Request):
    """Debug page to test API connections"""
    try:
        return templates.TemplateResponse("debug.html", {"request": request})
    except Exception as e:
        return HTMLResponse(f"<h1>Error</h1><p>{str(e)}</p>")