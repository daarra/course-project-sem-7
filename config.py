"""
Конфигурация приложения.
Загружает переменные окружения из .env файла. (нужно заполнить по примеру)
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Настройки приложения."""
    
    # Название приложения
    APP_NAME: str = "English Online Scheduler"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    
    # База данных
    # Для разработки используем SQLite (проще для тестирования)
    # Для продакшена используйте PostgreSQL
    DATABASE_URL: str = "sqlite:///./scheduler.db"
    
    # JWT
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Zoom API (OAuth 2.0)
    ZOOM_ACCOUNT_ID: Optional[str] = None  # Account ID для OAuth 2.0
    ZOOM_CLIENT_ID: Optional[str] = None   # Client ID (бывший API Key)
    ZOOM_CLIENT_SECRET: Optional[str] = None  # Client Secret (бывший API Secret)
    ZOOM_USER_ID: Optional[str] = None  # Email пользователя Zoom для создания конференций
    ZOOM_USE_MOCK: bool = True  # Использовать mock режим (для тестирования без реальных ключей)
    ZOOM_WEBHOOK_SECRET: Optional[str] = None  # Секретный ключ для валидации webhook запросов
    # Устаревшие поля (для обратной совместимости)
    ZOOM_API_KEY: Optional[str] = None  # Deprecated: используйте ZOOM_CLIENT_ID
    ZOOM_API_SECRET: Optional[str] = None  # Deprecated: используйте ZOOM_CLIENT_SECRET
    
    # Notification Service (устаревшее, используется для обратной совместимости)
    NOTIFICATION_SERVICE_URL: str = "http://localhost:8001"
    
    # SMTP настройки для отправки email через mail.ru
    SMTP_ENABLED: bool = True  # Использовать SMTP вместо Notification Service
    SMTP_HOST: str = "smtp.mail.ru"
    SMTP_PORT: int = 465  # Порт для SSL
    SMTP_USERNAME: Optional[str] = None  # Email отправителя (например, your-email@mail.ru)
    SMTP_PASSWORD: Optional[str] = None  # Пароль для внешних приложений mail.ru
    SMTP_FROM_EMAIL: Optional[str] = None  # Email отправителя (можно оставить None, будет использован SMTP_USERNAME)
    SMTP_FROM_NAME: str = "English School"  # Имя отправителя
    SMTP_USE_SSL: bool = True  # Использовать SSL (для порта 465) или TLS (для порта 587)
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()




