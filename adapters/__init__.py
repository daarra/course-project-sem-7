"""
Адаптеры для внешних систем (Zoom, Notification Service).
"""
from .zoom_adapter import ZoomAdapter, ZoomAdapterError, get_zoom_adapter
from .notification_adapter import (
    NotificationAdapter,
    NotificationAdapterError,
    get_notification_adapter
)

__all__ = [
    "ZoomAdapter",
    "ZoomAdapterError",
    "get_zoom_adapter",
    "NotificationAdapter",
    "NotificationAdapterError",
    "get_notification_adapter"
]

