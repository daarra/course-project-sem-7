"""
Роутер для обработки Webhooks от Zoom API.
Позволяет получать события о состоянии конференций (начало, конец, участники и т.д.).
"""
from fastapi import APIRouter, Request, Header, HTTPException, Depends
from fastapi.responses import Response
from typing import Optional
import json
import hmac
import hashlib
import logging

from config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])

# Секретный ключ для валидации webhook запросов (настройте в .env)
WEBHOOK_SECRET = getattr(settings, 'ZOOM_WEBHOOK_SECRET', None)


def verify_webhook_signature(
    payload: bytes,
    signature: str,
    timestamp: str
) -> bool:
    """
    Проверка подписи webhook запроса от Zoom.
    
    Args:
        payload: Тело запроса
        signature: Подпись из заголовка x-zoom-signature
        timestamp: Временная метка из заголовка x-zoom-request-timestamp
    
    Returns:
        True если подпись валидна
    """
    if not WEBHOOK_SECRET:
        logger.warning("Webhook secret not configured, skipping signature verification")
        return True
    
    # Формируем строку для проверки: timestamp + payload
    message = f"v0:{timestamp}:{payload.decode('utf-8')}"
    
    # Вычисляем HMAC-SHA256
    expected_signature = hmac.new(
        WEBHOOK_SECRET.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    # Сравниваем подписи
    return hmac.compare_digest(f"v0={expected_signature}", signature)


@router.post("/zoom")
async def zoom_webhook(
    request: Request,
    x_zoom_signature: Optional[str] = Header(None, alias="x-zoom-signature"),
    x_zoom_request_timestamp: Optional[str] = Header(None, alias="x-zoom-request-timestamp")
):
    """
    Эндпоинт для получения webhook событий от Zoom.
    
    Поддерживаемые события:
    - meeting.started - встреча началась
    - meeting.ended - встреча закончилась
    - meeting.participant_joined - участник присоединился
    - meeting.participant_left - участник вышел
    
    Подробнее: https://marketplace.zoom.us/docs/api-reference/zoom-api/events/
    """
    try:
        # Получаем тело запроса
        payload = await request.body()
        payload_str = payload.decode('utf-8')
        data = json.loads(payload_str)
        
        # Проверяем подпись (если настроена)
        if x_zoom_signature and x_zoom_request_timestamp:
            if not verify_webhook_signature(payload, x_zoom_signature, x_zoom_request_timestamp):
                logger.warning(f"Invalid webhook signature: {x_zoom_signature}")
                raise HTTPException(status_code=401, detail="Invalid signature")
        
        # Извлекаем информацию о событии
        event_type = data.get("event")
        payload_data = data.get("payload", {})
        
        logger.info(f"Received Zoom webhook: event={event_type}, payload={payload_data}")
        
        # Обрабатываем разные типы событий
        if event_type == "meeting.started":
            meeting_id = payload_data.get("object", {}).get("id")
            logger.info(f"Meeting started: {meeting_id}")
            # Здесь можно обновить статус занятия в БД
        
        elif event_type == "meeting.ended":
            meeting_id = payload_data.get("object", {}).get("id")
            logger.info(f"Meeting ended: {meeting_id}")
            # Здесь можно отметить занятие как завершенное
        
        elif event_type == "meeting.participant_joined":
            meeting_id = payload_data.get("object", {}).get("id")
            participant = payload_data.get("object", {}).get("participant", {})
            logger.info(f"Participant joined meeting {meeting_id}: {participant.get('user_name')}")
        
        elif event_type == "meeting.participant_left":
            meeting_id = payload_data.get("object", {}).get("id")
            participant = payload_data.get("object", {}).get("participant", {})
            logger.info(f"Participant left meeting {meeting_id}: {participant.get('user_name')}")
        
        # Отвечаем Zoom, что событие получено
        return Response(
            status_code=200,
            content=json.dumps({"status": "success"}),
            media_type="application/json"
        )
        
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in webhook: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    except Exception as e:
        logger.error(f"Error processing webhook: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/zoom/verification")
async def zoom_webhook_verification(
    request: Request
):
    """
    Эндпоинт для верификации webhook при регистрации в Zoom.
    Zoom отправляет GET запрос для проверки, что эндпоинт существует.
    """
    # Zoom ожидает в ответе строку из query параметра
    plain_token = request.query_params.get("plainToken")
    
    if plain_token and WEBHOOK_SECRET:
        # Вычисляем encrypted token для ответа Zoom
        encrypted_token = hmac.new(
            WEBHOOK_SECRET.encode('utf-8'),
            plain_token.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return Response(content=encrypted_token, media_type="text/plain")
    
    return Response(content="OK", media_type="text/plain")


