"""
Адаптер для интеграции с Zoom API.
Обеспечивает создание, получение и удаление конференций Zoom.
"""
import requests
import jwt
import time
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import logging

from config import settings

logger = logging.getLogger(__name__)


class ZoomAdapterError(Exception):
    """Исключение для ошибок Zoom Adapter."""
    pass


class ZoomAdapter:
    """Адаптер для работы с Zoom API."""
    
    BASE_URL = "https://api.zoom.us/v2"
    
    def __init__(self, use_mock: Optional[bool] = None):
        """
        Инициализация адаптера Zoom (OAuth 2.0).
        
        Args:
            use_mock: Использовать mock режим (если None, берется из settings.ZOOM_USE_MOCK)
        """
        self.use_mock = use_mock if use_mock is not None else settings.ZOOM_USE_MOCK
        
        # OAuth 2.0 credentials (новый способ)
        self.account_id = settings.ZOOM_ACCOUNT_ID
        self.client_id = settings.ZOOM_CLIENT_ID or settings.ZOOM_API_KEY  # Обратная совместимость
        self.client_secret = settings.ZOOM_CLIENT_SECRET or settings.ZOOM_API_SECRET  # Обратная совместимость
        self.user_id = settings.ZOOM_USER_ID
        
        # Устаревшие поля для обратной совместимости
        self.api_key = self.client_id
        self.api_secret = self.client_secret
        
        self._access_token: Optional[str] = None
        self._token_expires_at: Optional[datetime] = None
        
        if self.use_mock:
            logger.info("Zoom Adapter: Using MOCK mode (no real API calls)")
        elif not self.client_id or not self.client_secret or not self.account_id:
            logger.warning("Zoom OAuth 2.0 credentials not fully configured. Using MOCK mode.")
            logger.warning(f"Required: ZOOM_ACCOUNT_ID, ZOOM_CLIENT_ID, ZOOM_CLIENT_SECRET")
            self.use_mock = True
        else:
            logger.info("Zoom Adapter: Using OAuth 2.0 authentication")
    
    def _generate_jwt_token(self) -> str:
        """
        Генерация JWT токена (устаревший метод, используется для обратной совместимости).
        Для новых интеграций используйте OAuth 2.0 через _get_oauth_token().
        """
        if not self.client_id or not self.client_secret:
            raise ZoomAdapterError("Zoom API credentials not configured")
        
        # JWT payload для Zoom (старый способ)
        payload = {
            "iss": self.client_id,
            "exp": int(time.time()) + 3600  # Токен действует 1 час
        }
        
        # Генерация токена
        token = jwt.encode(payload, self.client_secret, algorithm="HS256")
        return token
    
    def _get_oauth_token(self) -> str:
        """
        Получение OAuth 2.0 access token для Zoom API.
        Использует Server-to-Server OAuth с Account-level credentials.
        
        Returns:
            Access token для использования в API запросах
        """
        if not self.account_id or not self.client_id or not self.client_secret:
            raise ZoomAdapterError("Zoom OAuth 2.0 credentials not configured (need ACCOUNT_ID, CLIENT_ID, CLIENT_SECRET)")
        
        # Проверяем, есть ли еще действующий токен (кэшируем на 90% от времени жизни)
        if self._access_token and self._token_expires_at:
            if datetime.now() < self._token_expires_at:
                return self._access_token
        
        try:
            # OAuth 2.0 Server-to-Server токен запрос
            url = "https://zoom.us/oauth/token"
            
            # Basic Auth: base64(client_id:client_secret)
            import base64
            credentials = f"{self.client_id}:{self.client_secret}"
            auth_string = base64.b64encode(credentials.encode()).decode()
            
            params = {
                "grant_type": "account_credentials",
                "account_id": self.account_id
            }
            
            headers = {
                "Authorization": f"Basic {auth_string}",
                "Content-Type": "application/x-www-form-urlencoded"
            }
            
            logger.info("Requesting Zoom OAuth 2.0 access token...")
            response = requests.post(url, data=params, headers=headers, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            self._access_token = data["access_token"]
            expires_in = data.get("expires_in", 3600)  # Обычно 3600 секунд (1 час)
            # Кэшируем токен на 90% от времени жизни (как в Java версии: expiresIn * 900L / 1000)
            cache_duration = int(expires_in * 0.9)
            self._token_expires_at = datetime.now() + timedelta(seconds=cache_duration)
            
            logger.info(f"Zoom OAuth token obtained, expires in {expires_in} seconds, cached for {cache_duration} seconds")
            return self._access_token
            
        except requests.HTTPError as e:
            error_msg = f"Failed to get Zoom OAuth token: HTTP {e.response.status_code} - {e.response.text}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except requests.RequestException as e:
            error_msg = f"Failed to get Zoom OAuth token: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except Exception as e:
            error_msg = f"Unexpected error getting Zoom OAuth token: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
    
    def _get_access_token(self) -> str:
        """
        Получение access token для Zoom API.
        Использует OAuth 2.0 (новый способ) или JWT (для обратной совместимости).
        """
        # Используем OAuth 2.0 если есть account_id
        if self.account_id:
            return self._get_oauth_token()
        else:
            # Fallback на JWT (старый способ)
            return self._generate_jwt_token()
    
    def _encode_credentials(self) -> str:
        """Кодирование credentials для Basic Auth."""
        import base64
        credentials = f"{self.api_key}:{self.api_secret}"
        return base64.b64encode(credentials.encode()).decode()
    
    def _get_headers(self) -> Dict[str, str]:
        """Получение заголовков для запросов к Zoom API."""
        if self.use_mock:
            return {"Content-Type": "application/json"}
        token = self._get_access_token()
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
    
    def _create_mock_meeting(
        self,
        topic: str,
        start_time: datetime,
        duration_minutes: int
    ) -> Dict[str, Any]:
        """
        Создание mock конференции Zoom (для тестирования без реального API).
        
        Args:
            topic: Тема конференции
            start_time: Время начала
            duration_minutes: Длительность в минутах
        
        Returns:
            Dict с mock данными конференции
        """
        import random
        import string
        
        # Генерируем mock ID и URL
        meeting_id = ''.join(random.choices(string.ascii_letters + string.digits, k=11))
        join_id = ''.join(random.choices(string.digits, k=10))
        
        return {
            "id": meeting_id,
            "join_url": f"https://zoom.us/j/{join_id}",
            "start_url": f"https://zoom.us/s/{join_id}?zak=test_token",
            "topic": topic,
            "start_time": start_time.isoformat(),
            "duration": duration_minutes
        }
    
    def create_meeting(
        self,
        topic: str,
        start_time: datetime,
        duration_minutes: int,
        user_id: Optional[str] = None,  # Не используется при OAuth 2.0, оставлено для обратной совместимости
        timezone: str = "Europe/Moscow"
    ) -> Dict[str, Any]:
        """
        Создание новой конференции Zoom.
        
        При использовании OAuth 2.0 с Account-level credentials используется endpoint /users/me/meetings
        (как в Java версии), где 'me' означает текущий авторизованный аккаунт.
        
        Args:
            user_id: ID пользователя Zoom (не используется при OAuth 2.0, оставлено для обратной совместимости)
            topic: Тема конференции
            start_time: Время начала (datetime объект)
            duration_minutes: Длительность в минутах
            timezone: Часовой пояс (по умолчанию Europe/Moscow, как в Java версии)
        
        Returns:
            Dict с данными созданной конференции (id, join_url, start_url и т.д.)
        
        Raises:
            ZoomAdapterError: При ошибке создания конференции
        """
        # Проверяем mock режим первым делом
        if self.use_mock:
            logger.info(f"Mock: Creating Zoom meeting: topic={topic}, start_time={start_time}")
            return self._create_mock_meeting(topic, start_time, duration_minutes)
        
        if not self.client_id or not self.client_secret:
            raise ZoomAdapterError("Zoom API credentials not configured")
        
        try:
            # При использовании OAuth 2.0 используем /users/me/meetings (как в Java версии)
            # 'me' означает текущий авторизованный пользователь через токен
            url = f"{self.BASE_URL}/users/me/meetings"
            
            # Форматируем время для Zoom API (ISO 8601 local time, без timezone suffix)
            start_time_str = start_time.strftime("%Y-%m-%dT%H:%M:%S")
            
            payload = {
                "topic": topic,
                "type": 2,  # 2 = Scheduled meeting
                "start_time": start_time_str,
                "duration": duration_minutes,
                "timezone": timezone,
                "settings": {
                    "host_video": True,
                    "participant_video": True,
                    "join_before_host": False,
                    "mute_upon_entry": True,  # Изменено на True (как в Java версии)
                    "waiting_room": True,  # Добавлено (как в Java версии)
                    "approval_type": 0,  # 0 = Automatically approve
                    "audio": "both",  # both = Telephone and VoIP
                    "auto_recording": "none"
                }
            }
            
            headers = self._get_headers()
            
            logger.info(f"Creating Zoom meeting: topic={topic}, start_time={start_time_str}")
            response = requests.post(url, json=payload, headers=headers, timeout=10)
            
            if response.status_code == 201:
                meeting_data = response.json()
                logger.info(f"Zoom meeting created successfully: id={meeting_data.get('id')}")
                return {
                    "id": meeting_data.get("id"),
                    "join_url": meeting_data.get("join_url"),
                    "start_url": meeting_data.get("start_url"),
                    "topic": meeting_data.get("topic"),
                    "start_time": meeting_data.get("start_time"),
                    "duration": meeting_data.get("duration")
                }
            else:
                error_msg = f"Zoom API returned status {response.status_code}: {response.text}"
                logger.error(error_msg)
                raise ZoomAdapterError(error_msg)
                
        except requests.Timeout:
            error_msg = "Zoom API request timeout"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except requests.RequestException as e:
            error_msg = f"Zoom API request failed: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except ZoomAdapterError:
            raise
        except Exception as e:
            error_msg = f"Unexpected error creating Zoom meeting: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
    
    def update_meeting(
        self,
        meeting_id: str,
        start_time: Optional[datetime] = None,
        duration_minutes: Optional[int] = None,
        topic: Optional[str] = None,
        timezone: str = "Europe/Moscow"
    ) -> Dict[str, Any]:
        """
        Обновление существующей конференции Zoom.
        
        Args:
            meeting_id: ID конференции для обновления
            start_time: Новое время начала (datetime объект)
            duration_minutes: Новая длительность в минутах
            topic: Новая тема конференции
            timezone: Часовой пояс (по умолчанию Europe/Moscow)
        
        Returns:
            Dict с обновленными данными конференции
        
        Raises:
            ZoomAdapterError: При ошибке обновления конференции
        """
        if self.use_mock:
            logger.info(f"Mock: Updating Zoom meeting {meeting_id}: start_time={start_time}, duration={duration_minutes}")
            return {
                "id": meeting_id,
                "join_url": f"https://zoom.us/j/{meeting_id[-10:]}",
                "topic": topic or "Mock Meeting",
                "start_time": start_time.isoformat() if start_time else None,
                "duration": duration_minutes
            }
        
        if not self.client_id or not self.client_secret:
            raise ZoomAdapterError("Zoom API credentials not configured")
        
        if not meeting_id:
            raise ZoomAdapterError("Meeting ID is required for update")
        
        try:
            url = f"{self.BASE_URL}/meetings/{meeting_id}"
            
            payload = {}
            
            if start_time is not None:
                # Форматируем время для Zoom API (ISO 8601 local time, без timezone suffix)
                start_time_str = start_time.strftime("%Y-%m-%dT%H:%M:%S")
                payload["start_time"] = start_time_str
                payload["timezone"] = timezone
            
            if duration_minutes is not None:
                payload["duration"] = duration_minutes
            
            if topic is not None:
                payload["topic"] = topic
            
            # Если нечего обновлять
            if not payload:
                logger.warning(f"No fields to update for meeting {meeting_id}")
                return self.get_meeting(meeting_id)
            
            headers = self._get_headers()
            
            logger.info(f"Updating Zoom meeting {meeting_id}: {payload}")
            response = requests.patch(url, json=payload, headers=headers, timeout=10)
            
            if response.status_code == 204:
                # 204 No Content - успешное обновление
                logger.info(f"Zoom meeting {meeting_id} updated successfully")
                # Получаем обновленную информацию о встрече
                return self.get_meeting(meeting_id)
            else:
                error_msg = f"Zoom API returned status {response.status_code}: {response.text}"
                logger.error(error_msg)
                raise ZoomAdapterError(error_msg)
                
        except requests.Timeout:
            error_msg = f"Zoom API request timeout while updating meeting {meeting_id}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except requests.RequestException as e:
            error_msg = f"Zoom API request failed while updating meeting {meeting_id}: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except ZoomAdapterError:
            raise
        except Exception as e:
            error_msg = f"Unexpected error updating Zoom meeting {meeting_id}: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
    
    def get_meeting(self, meeting_id: str) -> Dict[str, Any]:
        """
        Получение информации о конференции Zoom.
        
        Args:
            meeting_id: ID конференции
        
        Returns:
            Dict с данными конференции
        
        Raises:
            ZoomAdapterError: При ошибке получения конференции
        """
        if self.use_mock:
            logger.info(f"Mock: Getting Zoom meeting {meeting_id}")
            return {
                "id": meeting_id,
                "join_url": f"https://zoom.us/j/{meeting_id[-10:]}",
                "topic": "Mock Meeting",
                "status": "waiting"
            }
        
        if not self.client_id or not self.client_secret:
            raise ZoomAdapterError("Zoom API credentials not configured")
        
        try:
            url = f"{self.BASE_URL}/meetings/{meeting_id}"
            headers = self._get_headers()
            
            logger.info(f"Getting Zoom meeting: id={meeting_id}")
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                meeting_data = response.json()
                logger.info(f"Zoom meeting retrieved: id={meeting_id}")
                return meeting_data
            elif response.status_code == 404:
                error_msg = f"Zoom meeting not found: {meeting_id}"
                logger.warning(error_msg)
                raise ZoomAdapterError(error_msg)
            else:
                error_msg = f"Zoom API returned status {response.status_code}: {response.text}"
                logger.error(error_msg)
                raise ZoomAdapterError(error_msg)
                
        except requests.Timeout:
            error_msg = "Zoom API request timeout"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except requests.RequestException as e:
            error_msg = f"Zoom API request failed: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except ZoomAdapterError:
            raise
        except Exception as e:
            error_msg = f"Unexpected error getting Zoom meeting: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
    
    def delete_meeting(self, meeting_id: str) -> bool:
        """
        Удаление конференции Zoom.
        
        Args:
            meeting_id: ID конференции
        
        Returns:
            True если успешно удалено
        
        Raises:
            ZoomAdapterError: При ошибке удаления конференции
        """
        if self.use_mock:
            logger.info(f"Mock: Deleting Zoom meeting {meeting_id}")
            return True
        
        if not self.client_id or not self.client_secret:
            raise ZoomAdapterError("Zoom API credentials not configured")
        
        try:
            url = f"{self.BASE_URL}/meetings/{meeting_id}"
            headers = self._get_headers()
            
            logger.info(f"Deleting Zoom meeting: id={meeting_id}")
            response = requests.delete(url, headers=headers, timeout=10)
            
            if response.status_code == 204:
                logger.info(f"Zoom meeting deleted: id={meeting_id}")
                return True
            elif response.status_code == 404:
                error_msg = f"Zoom meeting not found: {meeting_id}"
                logger.warning(error_msg)
                # Не считаем это критичной ошибкой - конференция уже удалена
                return True
            else:
                error_msg = f"Zoom API returned status {response.status_code}: {response.text}"
                logger.error(error_msg)
                raise ZoomAdapterError(error_msg)
                
        except requests.Timeout:
            error_msg = "Zoom API request timeout"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except requests.RequestException as e:
            error_msg = f"Zoom API request failed: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)
        except ZoomAdapterError:
            raise
        except Exception as e:
            error_msg = f"Unexpected error deleting Zoom meeting: {str(e)}"
            logger.error(error_msg)
            raise ZoomAdapterError(error_msg)


# Singleton instance
_zoom_adapter_instance: Optional[ZoomAdapter] = None


def get_zoom_adapter() -> ZoomAdapter:
    """
    Получение singleton экземпляра Zoom Adapter.
    
    Returns:
        Экземпляр ZoomAdapter
    """
    global _zoom_adapter_instance
    if _zoom_adapter_instance is None:
        _zoom_adapter_instance = ZoomAdapter()
    return _zoom_adapter_instance

