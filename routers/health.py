"""
Роутер для health check эндпоинтов.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import get_db

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/db")
async def health_db(db: Session = Depends(get_db)):
    """Проверка подключения к базе данных."""
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "database": "disconnected", "error": str(e)}


@router.get("/zoom")
async def health_zoom():
    """Проверка доступности Zoom API (OAuth 2.0)."""
    from adapters import get_zoom_adapter
    from config import settings
    
    try:
        zoom_adapter = get_zoom_adapter()
        if zoom_adapter.use_mock:
            return {
                "status": "healthy",
                "mode": "mock",
                "message": "Zoom adapter is in mock mode (for testing without API keys)"
            }
        else:
            # Проверяем наличие всех необходимых credentials
            missing = []
            if not settings.ZOOM_ACCOUNT_ID:
                missing.append("ZOOM_ACCOUNT_ID")
            if not settings.ZOOM_CLIENT_ID:
                missing.append("ZOOM_CLIENT_ID")
            if not settings.ZOOM_CLIENT_SECRET:
                missing.append("ZOOM_CLIENT_SECRET")
            
            if missing:
                return {
                    "status": "unhealthy",
                    "mode": "oauth2",
                    "error": f"Missing credentials: {', '.join(missing)}",
                    "message": "Zoom OAuth 2.0 credentials not fully configured"
                }
            
            # Попытка получить OAuth токен для проверки
            try:
                token = zoom_adapter._get_oauth_token()
                return {
                    "status": "healthy",
                    "mode": "oauth2",
                    "auth_type": "OAuth 2.0 Server-to-Server",
                    "message": "Zoom OAuth 2.0 credentials configured and working",
                    "token_expires_at": zoom_adapter._token_expires_at.isoformat() if zoom_adapter._token_expires_at else None
                }
            except Exception as e:
                return {
                    "status": "unhealthy",
                    "mode": "oauth2",
                    "error": str(e),
                    "message": "Failed to obtain OAuth 2.0 token - check credentials"
                }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e)
        }


@router.get("/notification")
async def health_notification():
    """Проверка доступности Notification Service (заглушка)."""
    # TODO: Реализовать реальную проверку Notification Service
    return {"status": "not_implemented", "message": "Notification Service health check will be implemented"}




