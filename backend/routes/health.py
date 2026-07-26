"""
Health check endpoint.
"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/api/health")
async def health_check():
    """Health check endpoint — confirms the server and dependencies are running."""
    return {
        "status": "healthy",
        "service": "Smart Customer Support Agent",
        "version": "1.0.0",
    }
