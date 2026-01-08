"""
Планировщик для автоматической отправки напоминаний о занятиях.
Отправляет напоминания за 24 часа и за 1 час до начала занятия.
"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta, timezone
import logging
from typing import Optional
import pytz

from database import get_db
from models.models import Lesson, LessonStatus, Student, Teacher
from adapters.notification_adapter import get_notification_adapter, NotificationAdapterError

logger = logging.getLogger(__name__)


class ReminderScheduler:
    """Планировщик напоминаний о занятиях."""
    
    def __init__(self):
        """Инициализация планировщика."""
        self.scheduler: Optional[BackgroundScheduler] = None
        self.notification_adapter = get_notification_adapter()
    
    def start(self):
        """Запуск планировщика."""
        if self.scheduler and self.scheduler.running:
            logger.warning("Scheduler is already running")
            return
        
        self.scheduler = BackgroundScheduler()
        # Проверяем каждые 5 минут
        self.scheduler.add_job(
            self.check_and_send_reminders,
            trigger=IntervalTrigger(minutes=5),
            id='check_reminders',
            name='Check and send lesson reminders',
            replace_existing=True
        )
        self.scheduler.start()
        logger.info("Reminder scheduler started")
    
    def stop(self):
        """Остановка планировщика."""
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Reminder scheduler stopped")
    
    def check_and_send_reminders(self):
        """Проверка занятий и отправка напоминаний."""
        try:
            db = next(get_db())
            # Используем UTC для корректного сравнения с БД (где datetime хранится в UTC)
            now = datetime.now(timezone.utc)
            
            # Проверяем напоминания за 24 часа (от 23 до 25 часов до занятия)
            # Чтобы не отправлять повторно, если уже отправлено
            time_24h_min = now + timedelta(hours=23)
            time_24h_max = now + timedelta(hours=25)
            
            lessons_24h = db.query(Lesson).filter(
                Lesson.status == LessonStatus.PLANNED,
                Lesson.datetime >= time_24h_min,
                Lesson.datetime <= time_24h_max,
                Lesson.reminder_24h_sent.is_(None)
            ).all()
            
            for lesson in lessons_24h:
                try:
                    self._send_24h_reminder(lesson, db)
                except Exception as e:
                    logger.error(f"Failed to send 24h reminder for lesson {lesson.id}: {e}")
            
            # Проверяем напоминания за 1 час (от 50 минут до 70 минут до занятия)
            time_1h_min = now + timedelta(minutes=50)
            time_1h_max = now + timedelta(minutes=70)
            
            lessons_1h = db.query(Lesson).filter(
                Lesson.status == LessonStatus.PLANNED,
                Lesson.datetime >= time_1h_min,
                Lesson.datetime <= time_1h_max,
                Lesson.reminder_1h_sent.is_(None)
            ).all()
            
            for lesson in lessons_1h:
                try:
                    self._send_1h_reminder(lesson, db)
                except Exception as e:
                    logger.error(f"Failed to send 1h reminder for lesson {lesson.id}: {e}")
            
            db.close()
            
        except Exception as e:
            logger.error(f"Error in check_and_send_reminders: {e}")
            if 'db' in locals():
                db.close()
    
    def _send_24h_reminder(self, lesson: Lesson, db):
        """Отправка напоминания за 24 часа."""
        student = db.query(Student).filter(Student.id == lesson.student_id).first()
        if not student:
            logger.warning(f"Student not found for lesson {lesson.id}")
            return
        
        # Получаем информацию о преподавателе
        teacher = db.query(Teacher).filter(Teacher.id == lesson.teacher_id).first()
        teacher_name = teacher.full_name if teacher else None
        
        try:
            # Конвертируем UTC время в локальное (Europe/Moscow)
            moscow_tz = pytz.timezone('Europe/Moscow')
            # lesson.datetime - это timezone-aware datetime (UTC)
            lesson_datetime_utc = lesson.datetime
            if lesson_datetime_utc.tzinfo is None:
                # Если timezone не указан, считаем что это UTC
                lesson_datetime_utc = pytz.UTC.localize(lesson_datetime_utc)
            # Конвертируем в Moscow time
            lesson_datetime_local = lesson_datetime_utc.astimezone(moscow_tz)
            datetime_str = lesson_datetime_local.strftime("%Y-%m-%d %H:%M")
            self.notification_adapter.send_lesson_reminder(
                student_id=student.id,
                student_email="dnlkndr@mail.ru",  # Все уведомления на этот email
                lesson_id=lesson.id,
                lesson_datetime=datetime_str,
                reminder_type="24h_before",
                teacher_name=teacher_name,
                lesson_topic=lesson.topic,
                duration_minutes=lesson.duration_minutes,
                zoom_link=lesson.zoom_link
            )
            
            lesson.reminder_24h_sent = datetime.now()
            db.commit()
            logger.info(f"24h reminder sent for lesson {lesson.id} to {student.email}")
            
        except NotificationAdapterError as e:
            logger.error(f"Notification adapter error for lesson {lesson.id}: {e}")
            # Не обновляем reminder_24h_sent при ошибке, чтобы попытаться отправить снова
        except Exception as e:
            logger.error(f"Unexpected error sending 24h reminder for lesson {lesson.id}: {e}")
            db.rollback()
    
    def _send_1h_reminder(self, lesson: Lesson, db):
        """Отправка напоминания за 1 час."""
        student = db.query(Student).filter(Student.id == lesson.student_id).first()
        if not student:
            logger.warning(f"Student not found for lesson {lesson.id}")
            return
        
        # Получаем информацию о преподавателе
        teacher = db.query(Teacher).filter(Teacher.id == lesson.teacher_id).first()
        teacher_name = teacher.full_name if teacher else None
        
        try:
            # Конвертируем UTC время в локальное (Europe/Moscow)
            moscow_tz = pytz.timezone('Europe/Moscow')
            # lesson.datetime - это timezone-aware datetime (UTC)
            lesson_datetime_utc = lesson.datetime
            if lesson_datetime_utc.tzinfo is None:
                # Если timezone не указан, считаем что это UTC
                lesson_datetime_utc = pytz.UTC.localize(lesson_datetime_utc)
            # Конвертируем в Moscow time
            lesson_datetime_local = lesson_datetime_utc.astimezone(moscow_tz)
            datetime_str = lesson_datetime_local.strftime("%Y-%m-%d %H:%M")
            self.notification_adapter.send_lesson_reminder(
                student_id=student.id,
                student_email="dnlkndr@mail.ru",  # Все уведомления на этот email
                lesson_id=lesson.id,
                lesson_datetime=datetime_str,
                reminder_type="1h_before",
                teacher_name=teacher_name,
                lesson_topic=lesson.topic,
                duration_minutes=lesson.duration_minutes,
                zoom_link=lesson.zoom_link
            )
            
            lesson.reminder_1h_sent = datetime.now()
            db.commit()
            logger.info(f"1h reminder sent for lesson {lesson.id} to {student.email}")
            
        except NotificationAdapterError as e:
            logger.error(f"Notification adapter error for lesson {lesson.id}: {e}")
            # Не обновляем reminder_1h_sent при ошибке, чтобы попытаться отправить снова
        except Exception as e:
            logger.error(f"Unexpected error sending 1h reminder for lesson {lesson.id}: {e}")
            db.rollback()


# Singleton instance
_reminder_scheduler_instance: Optional[ReminderScheduler] = None


def get_reminder_scheduler() -> ReminderScheduler:
    """
    Получение singleton экземпляра планировщика напоминаний.
    
    Returns:
        Экземпляр ReminderScheduler
    """
    global _reminder_scheduler_instance
    if _reminder_scheduler_instance is None:
        _reminder_scheduler_instance = ReminderScheduler()
    return _reminder_scheduler_instance

