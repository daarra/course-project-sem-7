"""
Адаптер для интеграции с Notification Service и SMTP.
Обеспечивает отправку уведомлений ученикам через email (mail.ru SMTP) или внешний Notification Service.
"""
import requests
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from typing import Optional, Dict, Any
import logging

from config import settings

logger = logging.getLogger(__name__)


class NotificationAdapterError(Exception):
    """Исключение для ошибок Notification Adapter."""
    pass


class NotificationAdapter:
    """Адаптер для работы с Notification Service или SMTP (mail.ru)."""
    
    def __init__(self):
        """Инициализация адаптера."""
        self.use_smtp = settings.SMTP_ENABLED
        self.base_url = settings.NOTIFICATION_SERVICE_URL.rstrip('/') if not self.use_smtp else None
        
        if self.use_smtp:
            # Проверяем настройки SMTP
            if not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
                logger.warning("SMTP enabled but SMTP_USERNAME or SMTP_PASSWORD not configured. Notifications will not work.")
            else:
                logger.info(f"Using SMTP for notifications (host: {settings.SMTP_HOST}:{settings.SMTP_PORT})")
        else:
            if not self.base_url:
                logger.warning("Notification Service URL not configured. Notifications will not work.")
    
    def send_notification(
        self,
        notification_type: str,
        recipient_id: int,
        recipient_email: str,
        subject: str,
        message: str,
        lesson_id: Optional[int] = None,
        reminder_type: Optional[str] = None,
        delivery_method: str = "email"
    ) -> Dict[str, Any]:
        """
        Отправка уведомления через SMTP (mail.ru) или Notification Service.
        
        Args:
            notification_type: Тип уведомления (например, "lesson_reminder")
            recipient_id: ID получателя (ID ученика)
            recipient_email: Email получателя
            subject: Тема уведомления
            message: Текст уведомления
            lesson_id: ID занятия (опционально)
            reminder_type: Тип напоминания (например, "24h_before", "1h_before")
            delivery_method: Способ доставки ("email" или "telegram")
        
        Returns:
            Dict с результатом отправки (notification_id, status, sent_at и т.д.)
        
        Raises:
            NotificationAdapterError: При ошибке отправки уведомления
        """
        if delivery_method != "email":
            raise NotificationAdapterError(f"Delivery method '{delivery_method}' not supported. Only 'email' is supported.")
        
        if self.use_smtp:
            return self._send_via_smtp(
                recipient_email=recipient_email,
                subject=subject,
                message=message,
                notification_type=notification_type,
                recipient_id=recipient_id,
                lesson_id=lesson_id,
                reminder_type=reminder_type
            )
        else:
            return self._send_via_service(
                recipient_email=recipient_email,
                subject=subject,
                message=message,
                notification_type=notification_type,
                recipient_id=recipient_id,
                lesson_id=lesson_id,
                reminder_type=reminder_type,
                delivery_method=delivery_method
            )
    
    def _send_via_smtp(
        self,
        recipient_email: str,
        subject: str,
        message: str,
        notification_type: str,
        recipient_id: int,
        lesson_id: Optional[int] = None,
        reminder_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """Отправка email через SMTP mail.ru."""
        if not settings.SMTP_USERNAME or not settings.SMTP_PASSWORD:
            raise NotificationAdapterError("SMTP_USERNAME and SMTP_PASSWORD must be configured")
        
        try:
            # Формируем email
            from_email = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
            from_name = settings.SMTP_FROM_NAME
            
            msg = MIMEMultipart()
            msg['From'] = f"{from_name} <{from_email}>"
            msg['To'] = recipient_email
            msg['Subject'] = subject
            
            # Добавляем текст сообщения
            msg.attach(MIMEText(message, 'plain', 'utf-8'))
            
            # Подключаемся к SMTP серверу
            logger.info(
                f"Sending email via SMTP: recipient={recipient_email}, "
                f"subject={subject}, type={notification_type}"
            )
            
            if settings.SMTP_USE_SSL and settings.SMTP_PORT == 465:
                # Используем SSL (порт 465) для Mail.ru
                try:
                    context = ssl.create_default_context()
                    server = smtplib.SMTP_SSL(
                        settings.SMTP_HOST, 
                        settings.SMTP_PORT, 
                        timeout=30,
                        context=context
                    )
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    server.send_message(msg)
                    server.quit()
                except Exception as e:
                    logger.warning(f"SSL connection (465) failed: {e}, trying STARTTLS (587)")
                    # Fallback: пробуем через порт 587 с STARTTLS
                    try:
                        with smtplib.SMTP(settings.SMTP_HOST, 587, timeout=30) as server:
                            server.starttls(context=ssl.create_default_context())
                            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                            server.send_message(msg)
                    except Exception as e2:
                        raise NotificationAdapterError(f"Failed to connect via SSL (465) and STARTTLS (587): {e}, {e2}")
            else:
                # Используем TLS (порт 587)
                context = ssl.create_default_context()
                with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=30) as server:
                    server.starttls(context=context)
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    server.send_message(msg)
            
            sent_at = datetime.now().isoformat()
            notification_id = f"smtp_{recipient_id}_{lesson_id}_{sent_at}" if lesson_id else f"smtp_{recipient_id}_{sent_at}"
            
            logger.info(f"Email sent successfully via SMTP to {recipient_email}")
            
            return {
                "notification_id": notification_id,
                "status": "sent",
                "sent_at": sent_at,
                "delivery_method": "email"
            }
            
        except smtplib.SMTPAuthenticationError as e:
            error_msg = f"SMTP authentication failed: {str(e)}"
            logger.error(error_msg)
            raise NotificationAdapterError(error_msg)
        except smtplib.SMTPRecipientsRefused as e:
            error_msg = f"SMTP recipient refused: {str(e)}"
            logger.error(error_msg)
            raise NotificationAdapterError(error_msg)
        except smtplib.SMTPServerDisconnected as e:
            error_msg = f"SMTP server disconnected: {str(e)}"
            logger.error(error_msg)
            raise NotificationAdapterError(error_msg)
        except Exception as e:
            error_msg = f"Unexpected error sending email via SMTP: {str(e)}"
            logger.error(error_msg)
            raise NotificationAdapterError(error_msg)
    
    def _send_via_service(
        self,
        recipient_email: str,
        subject: str,
        message: str,
        notification_type: str,
        recipient_id: int,
        lesson_id: Optional[int] = None,
        reminder_type: Optional[str] = None,
        delivery_method: str = "email"
    ) -> Dict[str, Any]:
        """Отправка уведомления через внешний Notification Service (старый способ)."""
        if not self.base_url:
            raise NotificationAdapterError("Notification Service URL not configured")
        
        try:
            url = f"{self.base_url}/api/notifications/send"
            
            payload = {
                "type": notification_type,
                "recipient_id": recipient_id,
                "recipient_email": recipient_email,
                "subject": subject,
                "message": message,
                "delivery_method": delivery_method
            }
            
            # Добавляем опциональные поля
            if lesson_id is not None:
                payload["lesson_id"] = lesson_id
            if reminder_type:
                payload["reminder_type"] = reminder_type
            
            headers = {
                "Content-Type": "application/json"
            }
            
            logger.info(
                f"Sending notification via service: type={notification_type}, "
                f"recipient={recipient_email}, method={delivery_method}"
            )
            response = requests.post(url, json=payload, headers=headers, timeout=10)
            
            if response.status_code == 200:
                notification_data = response.json()
                logger.info(
                    f"Notification sent successfully: "
                    f"notification_id={notification_data.get('notification_id')}"
                )
                return {
                    "notification_id": notification_data.get("notification_id"),
                    "status": notification_data.get("status", "sent"),
                    "sent_at": notification_data.get("sent_at"),
                    "delivery_method": notification_data.get("delivery_method", delivery_method)
                }
            else:
                error_msg = (
                    f"Notification Service returned status {response.status_code}: "
                    f"{response.text}"
                )
                logger.error(error_msg)
                raise NotificationAdapterError(error_msg)
                
        except requests.Timeout:
            error_msg = "Notification Service request timeout"
            logger.error(error_msg)
            raise NotificationAdapterError(error_msg)
        except requests.ConnectionError:
            error_msg = "Notification Service connection error - service may be unavailable"
            logger.error(error_msg)
            raise NotificationAdapterError(error_msg)
        except requests.RequestException as e:
            error_msg = f"Notification Service request failed: {str(e)}"
            logger.error(error_msg)
            raise NotificationAdapterError(error_msg)
        except NotificationAdapterError:
            raise
        except Exception as e:
            error_msg = f"Unexpected error sending notification: {str(e)}"
            logger.error(error_msg)
            raise NotificationAdapterError(error_msg)
    
    def send_lesson_reminder(
        self,
        student_id: int,
        student_email: str,
        lesson_id: int,
        lesson_datetime: str,
        reminder_type: str,
        delivery_method: str = "email",
        teacher_name: Optional[str] = None,
        lesson_topic: Optional[str] = None,
        duration_minutes: Optional[int] = None,
        zoom_link: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Отправка напоминания о занятии.
        Вспомогательный метод для удобства.
        
        Args:
            student_id: ID ученика
            student_email: Email ученика
            lesson_id: ID занятия
            lesson_datetime: Дата и время занятия (строка формата "YYYY-MM-DD HH:MM")
            reminder_type: Тип напоминания ("24h_before" или "1h_before")
            delivery_method: Способ доставки ("email" или "telegram")
            teacher_name: Имя преподавателя (опционально)
            lesson_topic: Тема занятия (опционально)
            duration_minutes: Длительность занятия в минутах (опционально)
            zoom_link: Ссылка на Zoom конференцию (опционально)
        
        Returns:
            Dict с результатом отправки
        """
        # Форматируем дату и время для красивого отображения
        try:
            from datetime import datetime
            dt = datetime.strptime(lesson_datetime, "%Y-%m-%d %H:%M")
            date_formatted = dt.strftime("%d.%m.%Y")
            time_formatted = dt.strftime("%H:%M")
            weekday_ru = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
            weekday = weekday_ru[dt.weekday()]
        except:
            date_formatted = lesson_datetime
            time_formatted = ""
            weekday = ""
        
        # Формируем тему и сообщение в зависимости от типа напоминания
        if reminder_type == "24h_before":
            subject = f"📚 Напоминание: занятие завтра в {time_formatted}"
            message = self._create_24h_reminder_template(
                date_formatted=date_formatted,
                time_formatted=time_formatted,
                weekday=weekday,
                teacher_name=teacher_name,
                lesson_topic=lesson_topic,
                duration_minutes=duration_minutes,
                zoom_link=zoom_link
            )
        elif reminder_type == "1h_before":
            subject = f"⏰ Напоминание: занятие через час в {time_formatted}"
            message = self._create_1h_reminder_template(
                date_formatted=date_formatted,
                time_formatted=time_formatted,
                weekday=weekday,
                teacher_name=teacher_name,
                lesson_topic=lesson_topic,
                duration_minutes=duration_minutes,
                zoom_link=zoom_link
            )
        elif reminder_type == "cancelled":
            subject = "❌ Занятие отменено"
            message = f"К сожалению, занятие на {date_formatted} в {time_formatted} было отменено."
        else:
            subject = "📆 Напоминание о занятии"
            message = f"У вас занятие {date_formatted} в {time_formatted}."
        
        return self.send_notification(
            notification_type="lesson_reminder",
            recipient_id=student_id,
            recipient_email=student_email,
            subject=subject,
            message=message,
            lesson_id=lesson_id,
            reminder_type=reminder_type,
            delivery_method=delivery_method
        )
    
    def _create_24h_reminder_template(
        self,
        date_formatted: str,
        time_formatted: str,
        weekday: str,
        teacher_name: Optional[str] = None,
        lesson_topic: Optional[str] = None,
        duration_minutes: Optional[int] = None,
        zoom_link: Optional[str] = None
    ) -> str:
        """Создание шаблона напоминания за 24 часа."""
        template = f"""Здравствуйте!

📅 Напоминаем, что у вас запланировано занятие:

📆 Дата: {date_formatted} ({weekday})
⏰ Время: {time_formatted}"""
        
        if duration_minutes:
            hours = duration_minutes // 60
            minutes = duration_minutes % 60
            if hours > 0 and minutes > 0:
                duration_str = f"{hours} ч. {minutes} мин."
            elif hours > 0:
                duration_str = f"{hours} ч."
            else:
                duration_str = f"{minutes} мин."
            template += f"\n⏱ Длительность: {duration_str}"
        
        if teacher_name:
            template += f"\n👨‍🏫 Преподаватель: {teacher_name}"
        
        if lesson_topic:
            template += f"\n📚 Тема: {lesson_topic}"
        else:
            template += f"\n📚 Тема: будет определена на занятии"
        
        if zoom_link:
            template += f"""

🎥 Ссылка для подключения к Zoom:
{zoom_link}

💡 Рекомендуем подключиться за 5 минут до начала занятия."""
        else:
            template += f"""

💡 Ссылка для подключения будет отправлена дополнительно."""
        
        template += f"""

✨ Не забудьте подготовиться к занятию!
Если у вас возникнут вопросы, свяжитесь с нами заранее.

---
С уважением,
English School"""
        
        return template
    
    def _create_1h_reminder_template(
        self,
        date_formatted: str,
        time_formatted: str,
        weekday: str,
        teacher_name: Optional[str] = None,
        lesson_topic: Optional[str] = None,
        duration_minutes: Optional[int] = None,
        zoom_link: Optional[str] = None
    ) -> str:
        """Создание шаблона напоминания за 1 час."""
        template = f"""Здравствуйте!

⏰ Напоминание: ваше занятие начинается через 1 час!

📆 Дата: {date_formatted} ({weekday})
⏰ Время: {time_formatted}"""
        
        if duration_minutes:
            hours = duration_minutes // 60
            minutes = duration_minutes % 60
            if hours > 0 and minutes > 0:
                duration_str = f"{hours} ч. {minutes} мин."
            elif hours > 0:
                duration_str = f"{hours} ч."
            else:
                duration_str = f"{minutes} мин."
            template += f"\n⏱ Длительность: {duration_str}"
        
        if teacher_name:
            template += f"\n👨‍🏫 Преподаватель: {teacher_name}"
        
        if lesson_topic:
            template += f"\n📚 Тема: {lesson_topic}"
        
        if zoom_link:
            template += f"""

🎥 Ссылка для подключения к Zoom:
{zoom_link}

🚀 Пожалуйста, будьте готовы и подключитесь за 5 минут до начала!"""
        else:
            template += f"""

🚀 Пожалуйста, будьте готовы к занятию!"""
        
        template += f"""

---
С уважением,
English School"""
        
        return template


# Singleton instance
_notification_adapter_instance: Optional[NotificationAdapter] = None


def get_notification_adapter() -> NotificationAdapter:
    """
    Получение singleton экземпляра Notification Adapter.
    
    Returns:
        Экземпляр NotificationAdapter
    """
    global _notification_adapter_instance
    if _notification_adapter_instance is None:
        _notification_adapter_instance = NotificationAdapter()
    return _notification_adapter_instance


