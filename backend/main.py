"""
FastAPI application — Main entry point.
Mounts all routes, serves frontend, configures CORS and startup.
"""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import os

from backend.routes.health import router as health_router
from backend.routes.chat import router as chat_router
from backend.routes.admin import router as admin_router

# Create FastAPI app
app = FastAPI(
    title="Smart Customer Support Agent",
    description="AI-powered multi-agent customer support system with RAG and real-time chat",
    version="1.0.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routes
app.include_router(health_router)
app.include_router(chat_router)
app.include_router(admin_router)

# Serve frontend static files
frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
app.mount("/frontend", StaticFiles(directory=frontend_path), name="frontend")


@app.get("/")
async def serve_chat():
    """Serve the customer chat page."""
    return FileResponse(os.path.join(frontend_path, "index.html"))


@app.get("/admin")
async def serve_admin():
    """Serve the admin dashboard page."""
    return FileResponse(os.path.join(frontend_path, "admin.html"))
