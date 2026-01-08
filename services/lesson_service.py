"""
Сервис для управления занятиями.
Содержит бизнес-логику создания, обновления и отмены занятий с интеграцией Zoom и уведомлений.
"""
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional, Dict, Any, Union
import logging

from models.models import Lesson, Teacher, Student, LessonStatus, User, UserRole
from schemas.schemas import LessonCreate, LessonUpdate
from adapters import get_zoom_adapter, ZoomAdapterError
from adapters import get_notification_adapter, NotificationAdapterError
from config import settings

logger = logging.getLogger(__name__)


class LessonServiceError(Exception):
    """Исключение для ошибок Lesson Service."""
    pass


class UnauthorizedAccessError(LessonServiceError):
    """Исключение для ошибок доступа."""
    pass


class LessonService:
    """Сервис для работы с занятиями."""
    
    def __init__(self, db: Session):
        """
        Инициализация сервиса.
        
        Args:
            db: Сессия базы данных SQLAlchemy
        """
        self.db = db
        self.zoom_adapter = get_zoom_adapter()
        self.notification_adapter = get_notification_adapter()
    
    def create_lesson(
        self,
        lesson_data: LessonCreate,
        user_id: Optional[int] = None,
        user_role: Optional[UserRole] = None
    ) -> Dict[str, Any]:
        """
        Создание нового занятия с автоматической интеграцией Zoom и уведомлений.
        
        При использовании OAuth 2.0 email преподавателя не нужен, используется endpoint /users/me/meetings.
        
        Args:
            lesson_data: Данные для создания занятия
            user_id: ID пользователя (для проверки прав доступа, опционально)
            user_role: Роль пользователя (для проверки прав доступа, опционально)
        
        Returns:
            Dict с данными созданного занятия и предупреждениями (если были ошибки интеграции)
        
        Raises:
            LessonServiceError: При ошибке валидации или недостаточных правах
        """
        from datetime import datetime, timezone
        
        # Валидация: Дата занятия не должна быть в прошлом
        # Приводим datetime к UTC для сравнения
        if lesson_data.datetime.tzinfo is None:
            # Если datetime без timezone, считаем его UTC (как приходит из API обычно)
            lesson_datetime_utc = lesson_data.datetime.replace(tzinfo=timezone.utc)
        else:
            lesson_datetime_utc = lesson_data.datetime.astimezone(timezone.utc)
        
        now_utc = datetime.now(timezone.utc)
        if lesson_datetime_utc < now_utc:
            raise LessonServiceError("Дата и время занятия не могут быть в прошлом")
        
        # Валидация: Длительность занятия в разумных пределах (15-180 минут)
        # Эта проверка также выполняется на уровне Pydantic схемы, но дублируем для безопасности
        if lesson_data.duration_minutes < 15 or lesson_data.duration_minutes > 180:
            raise LessonServiceError("Длительность занятия должна быть от 15 до 180 минут")
        
        # Проверяем существование преподавателя и ученика
        teacher = self.db.query(Teacher).filter(Teacher.id == lesson_data.teacher_id).first()
        if not teacher:
            raise LessonServiceError(f"Teacher with id {lesson_data.teacher_id} not found")
        
        student = self.db.query(Student).filter(Student.id == lesson_data.student_id).first()
        if not student:
            raise LessonServiceError(f"Student with id {lesson_data.student_id} not found")
        
        # Проверка прав доступа: Преподаватель может создать занятие только для себя
        if user_id is not None and user_role is not None:
            if user_role == UserRole.TEACHER:
                # Получаем User для проверки related_teacher_id
                from models.models import User
                user = self.db.query(User).filter(User.id == user_id).first()
                if not user:
                    raise UnauthorizedAccessError("User not found")
                if user.related_teacher_id != lesson_data.teacher_id:
                    raise UnauthorizedAccessError("Преподаватель может создавать занятия только для себя")
        
        # Создаем занятие в БД
        new_lesson = Lesson(
            teacher_id=lesson_data.teacher_id,
            student_id=lesson_data.student_id,
            datetime=lesson_data.datetime,
            duration_minutes=lesson_data.duration_minutes,
            topic=lesson_data.topic,
            status=LessonStatus.PLANNED
        )
        
        self.db.add(new_lesson)
        self.db.flush()  # Получаем ID занятия
        
        warnings = []
        zoom_error = None
        
        # Пытаемся создать Zoom конференцию
        # При OAuth 2.0 user_id не используется, используется endpoint /users/me/meetings
        try:
            # Формируем тему как в Java версии: "Урок #{lessonId}" или используем переданную тему
            meeting_topic = lesson_data.topic or f"Урок #{new_lesson.id}"
            zoom_meeting = self.zoom_adapter.create_meeting(
                topic=meeting_topic,
                start_time=lesson_data.datetime,
                duration_minutes=lesson_data.duration_minutes
            )
            
            new_lesson.zoom_link = zoom_meeting.get("join_url")
            new_lesson.zoom_meeting_id = zoom_meeting.get("id")
            
            logger.info(f"Zoom meeting created for lesson {new_lesson.id}: {zoom_meeting.get('id')}")
            
        except ZoomAdapterError as e:
            zoom_error = str(e)
            warnings.append(f"Не удалось создать Zoom конференцию: {zoom_error}")
            logger.warning(f"Failed to create Zoom meeting for lesson {new_lesson.id}: {zoom_error}")
            # Продолжаем создание занятия без Zoom ссылки
        
        # Сохраняем занятие
        try:
            self.db.commit()
            self.db.refresh(new_lesson)
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to save lesson to database: {e}")
            raise LessonServiceError(f"Failed to save lesson: {str(e)}")
        
        # Пытаемся отправить первое уведомление (24 часа до занятия)
        # Но только если занятие создано более чем за 24 часа
        notification_sent = False
        notification_error = None
        
        if new_lesson.datetime > datetime.now():
            time_diff = new_lesson.datetime - datetime.now()
            # Отправляем напоминание только если до занятия больше 24 часов
            if time_diff.total_seconds() > 24 * 3600:
                try:
                    # Получаем информацию о преподавателе
                    teacher = self.db.query(Teacher).filter(Teacher.id == new_lesson.teacher_id).first()
                    teacher_name = teacher.full_name if teacher else None
                    
                    datetime_str = new_lesson.datetime.strftime("%Y-%m-%d %H:%M")
                    self.notification_adapter.send_lesson_reminder(
                        student_id=student.id,
                        student_email="dnlkndr@mail.ru",  # Все уведомления на этот email
                        lesson_id=new_lesson.id,
                        lesson_datetime=datetime_str,
                        reminder_type="24h_before",
                        teacher_name=teacher_name,
                        lesson_topic=new_lesson.topic,
                        duration_minutes=new_lesson.duration_minutes,
                        zoom_link=new_lesson.zoom_link
                    )
                    new_lesson.reminder_24h_sent = datetime.now()
                    notification_sent = True
                    self.db.commit()
                    logger.info(f"24h reminder sent for lesson {new_lesson.id}")
                    
                except NotificationAdapterError as e:
                    notification_error = str(e)
                    warnings.append(f"Не удалось отправить напоминание: {notification_error}")
                    logger.warning(f"Failed to send 24h reminder for lesson {new_lesson.id}: {notification_error}")
                    # Не блокируем создание занятия из-за ошибки уведомления
        
        # Формируем ответ
        result = {
            "id": new_lesson.id,
            "teacher_id": new_lesson.teacher_id,
            "student_id": new_lesson.student_id,
            "datetime": new_lesson.datetime,
            "duration_minutes": new_lesson.duration_minutes,
            "topic": new_lesson.topic,
            "status": new_lesson.status.value,
            "zoom_link": new_lesson.zoom_link,
            "zoom_meeting_id": new_lesson.zoom_meeting_id,
            "created_at": new_lesson.created_at
        }
        
        if warnings:
            result["warnings"] = warnings
            if zoom_error:
                result["zoom_error"] = zoom_error
        
        return result
    
    def get_lesson(self, lesson_id: int) -> Optional[Lesson]:
        """
        Получение занятия по ID.
        
        Args:
            lesson_id: ID занятия
        
        Returns:
            Объект Lesson или None
        """
        return self.db.query(Lesson).filter(Lesson.id == lesson_id).first()
    
    def find_lesson_with_authorization(
        self,
        lesson_id: int,
        user_id: int,
        user_role: UserRole
    ) -> Lesson:
        """
        Получение занятия с проверкой авторизации (как в Java версии).
        
        Args:
            lesson_id: ID занятия
            user_id: ID пользователя
            user_role: Роль пользователя
        
        Returns:
            Объект Lesson
        
        Raises:
            LessonServiceError: Если занятие не найдено
            UnauthorizedAccessError: Если у пользователя нет доступа к занятию
        """
        lesson = self.get_lesson(lesson_id)
        if not lesson:
            raise LessonServiceError(f"Lesson with id {lesson_id} not found")
        
        # ADMIN имеет доступ ко всем урокам
        if user_role == UserRole.ADMIN:
            return lesson
        
        # Получаем связанные ID преподавателя и ученика из User записи
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise UnauthorizedAccessError("User not found")
        
        # Проверяем, является ли пользователь преподавателем или учеником этого урока
        is_teacher = user.related_teacher_id is not None and user.related_teacher_id == lesson.teacher_id
        is_student = user.related_student_id is not None and user.related_student_id == lesson.student_id
        
        if not (is_teacher or is_student):
            raise UnauthorizedAccessError("Нет доступа к уроку")
        
        return lesson
    
    def update_lesson(
        self,
        lesson_id: int,
        lesson_update: Union[LessonUpdate, Any],  # Принимаем LessonUpdate или любой объект с атрибутами
        user_id: Optional[int] = None,
        user_role: Optional[UserRole] = None
    ) -> Lesson:
        """
        Обновление занятия (как в Java версии).
        
        Args:
            lesson_id: ID занятия
            lesson_update: Данные для обновления
            user_id: ID пользователя (для проверки авторизации, опционально)
            user_role: Роль пользователя (для проверки авторизации, опционально)
        
        Returns:
            Обновленный объект Lesson
        
        Raises:
            LessonServiceError: Если занятие не найдено или ошибка валидации
            UnauthorizedAccessError: Если у пользователя нет доступа
        """
        from datetime import datetime, timezone
        
        # Проверяем авторизацию, если указаны user_id и user_role
        if user_id is not None and user_role is not None:
            lesson = self.find_lesson_with_authorization(lesson_id, user_id, user_role)
        else:
            lesson = self.get_lesson(lesson_id)
            if not lesson:
                raise LessonServiceError(f"Lesson with id {lesson_id} not found")
        
        # Сохраняем старые значения ДО обновления (для обновления Zoom)
        old_datetime = lesson.datetime
        old_duration = lesson.duration_minutes
        old_topic = lesson.topic
        
        # Обновляем поля (только если они переданы, как в Java версии)
        update_fields = []
        datetime_changed = False
        duration_changed = False
        topic_changed = False
        
        if lesson_update.datetime is not None:
            # Валидация: Дата занятия не должна быть в прошлом
            # Приводим datetime к UTC для сравнения
            if lesson_update.datetime.tzinfo is None:
                lesson_datetime_utc = lesson_update.datetime.replace(tzinfo=timezone.utc)
            else:
                lesson_datetime_utc = lesson_update.datetime.astimezone(timezone.utc)
            
            now_utc = datetime.now(timezone.utc)
            if lesson_datetime_utc < now_utc:
                raise LessonServiceError("Дата и время занятия не могут быть в прошлом")
            
            datetime_changed = (lesson.datetime != lesson_update.datetime)
            lesson.datetime = lesson_update.datetime
            update_fields.append("datetime")
        if lesson_update.duration_minutes is not None:
            # Валидация: Длительность занятия в разумных пределах (15-180 минут)
            # Эта проверка также выполняется на уровне Pydantic схемы, но дублируем для безопасности
            if lesson_update.duration_minutes < 15 or lesson_update.duration_minutes > 180:
                raise LessonServiceError("Длительность занятия должна быть от 15 до 180 минут")
            duration_changed = (lesson.duration_minutes != lesson_update.duration_minutes)
            lesson.duration_minutes = lesson_update.duration_minutes
            update_fields.append("duration_minutes")
        if lesson_update.topic is not None:
            topic_changed = (lesson.topic != lesson_update.topic)
            lesson.topic = lesson_update.topic
            update_fields.append("topic")
        if lesson_update.status is not None:
            lesson.status = lesson_update.status
            update_fields.append("status")
        
        if not update_fields:
            logger.warning(f"No fields to update for lesson {lesson_id}")
            self.db.refresh(lesson)
            return lesson
        
        logger.info(f"Updating lesson {lesson_id} fields: {update_fields}")
        
        # Обновляем поле updated_at вручную (SQLAlchemy onupdate может не сработать при явном обновлении полей)
        from datetime import datetime
        lesson.updated_at = datetime.now()
        
        try:
            self.db.flush()  # Сначала flush для применения изменений
            self.db.commit()
            self.db.refresh(lesson)
            logger.info(f"Successfully updated lesson {lesson_id}")
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to update lesson {lesson_id}: {e}")
            raise LessonServiceError(f"Failed to update lesson: {str(e)}")
        
        # Обновляем Zoom встречу, если изменилось время, длительность или тема и есть zoom_meeting_id
        if lesson.zoom_meeting_id and (datetime_changed or duration_changed or topic_changed):
            try:
                update_start_time = lesson.datetime if datetime_changed else None
                update_duration = lesson.duration_minutes if duration_changed else None
                update_topic = lesson.topic if topic_changed else None
                
                logger.info(f"Updating Zoom meeting {lesson.zoom_meeting_id} for lesson {lesson_id}: datetime={datetime_changed}, duration={duration_changed}, topic={topic_changed}")
                zoom_meeting = self.zoom_adapter.update_meeting(
                    meeting_id=str(lesson.zoom_meeting_id),
                    start_time=update_start_time,
                    duration_minutes=update_duration,
                    topic=update_topic
                )
                logger.info(f"Zoom meeting {lesson.zoom_meeting_id} updated successfully")
                
                # Обновляем zoom_link если он изменился
                if zoom_meeting.get("join_url") and zoom_meeting.get("join_url") != lesson.zoom_link:
                    lesson.zoom_link = zoom_meeting.get("join_url")
                    self.db.commit()
                    logger.info(f"Updated zoom_link for lesson {lesson_id}")
                    
            except ZoomAdapterError as e:
                logger.warning(f"Failed to update Zoom meeting for lesson {lesson_id}: {str(e)}")
                # Не блокируем обновление занятия из-за ошибки Zoom - занятие уже обновлено
        
        return lesson
    
    def cancel_lesson(
        self, 
        lesson_id: int, 
        send_notification: bool = True,
        user_id: Optional[int] = None,
        user_role: Optional[UserRole] = None
    ) -> Lesson:
        """
        Отмена занятия с удалением Zoom конференции и отправкой уведомления.
        
        Args:
            lesson_id: ID занятия
            send_notification: Отправлять ли уведомление об отмене
            user_id: ID пользователя (для проверки прав доступа, опционально)
            user_role: Роль пользователя (для проверки прав доступа, опционально)
        
        Returns:
            Отмененное занятие
        
        Raises:
            LessonServiceError: Если занятие не найдено
            UnauthorizedAccessError: Если у пользователя нет прав на отмену занятия
        """
        # Проверяем авторизацию, если указаны user_id и user_role
        if user_id is not None and user_role is not None:
            lesson = self.find_lesson_with_authorization(lesson_id, user_id, user_role)
        else:
            lesson = self.get_lesson(lesson_id)
            if not lesson:
                raise LessonServiceError(f"Lesson with id {lesson_id} not found")
        
        # Удаляем Zoom конференцию, если она была создана
        if lesson.zoom_meeting_id:
            try:
                self.zoom_adapter.delete_meeting(lesson.zoom_meeting_id)
                logger.info(f"Zoom meeting {lesson.zoom_meeting_id} deleted for lesson {lesson_id}")
            except ZoomAdapterError as e:
                logger.warning(f"Failed to delete Zoom meeting for lesson {lesson_id}: {e}")
                # Продолжаем отмену занятия даже если не удалось удалить Zoom
        
        # Обновляем статус
        lesson.status = LessonStatus.CANCELLED
        lesson.zoom_link = None
        lesson.zoom_meeting_id = None
        
        # Отправляем уведомление об отмене
        if send_notification:
            student = self.db.query(Student).filter(Student.id == lesson.student_id).first()
            if student:
                try:
                    datetime_str = lesson.datetime.strftime("%Y-%m-%d %H:%M")
                    self.notification_adapter.send_lesson_reminder(
                        student_id=student.id,
                        student_email="dnlkndr@mail.ru",  # Все уведомления на этот email
                        lesson_id=lesson.id,
                        lesson_datetime=datetime_str,
                        reminder_type="cancelled"
                    )
                    logger.info(f"Cancellation notification sent for lesson {lesson_id}")
                except NotificationAdapterError as e:
                    logger.warning(f"Failed to send cancellation notification for lesson {lesson_id}: {e}")
        
        try:
            self.db.commit()
            self.db.refresh(lesson)
            return lesson
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to cancel lesson {lesson_id}: {e}")
            raise LessonServiceError(f"Failed to cancel lesson: {str(e)}")
    
    def retry_zoom_creation(self, lesson_id: int) -> Dict[str, Any]:
        """
        Повторная попытка создания Zoom конференции для занятия.
        
        Args:
            lesson_id: ID занятия
        
        Returns:
            Dict с результатом создания Zoom конференции
        
        Raises:
            LessonServiceError: Если занятие не найдено или уже имеет Zoom ссылку
        """
        lesson = self.get_lesson(lesson_id)
        if not lesson:
            raise LessonServiceError(f"Lesson with id {lesson_id} not found")
        
        if lesson.zoom_link:
            raise LessonServiceError(f"Lesson {lesson_id} already has Zoom meeting")
        
        teacher = self.db.query(Teacher).filter(Teacher.id == lesson.teacher_id).first()
        if not teacher:
            raise LessonServiceError(f"Teacher not found for lesson {lesson_id}")
        
        try:
            # При OAuth 2.0 user_id не используется, используется endpoint /users/me/meetings
            meeting_topic = lesson.topic or f"Урок #{lesson.id}"
            zoom_meeting = self.zoom_adapter.create_meeting(
                topic=meeting_topic,
                start_time=lesson.datetime,
                duration_minutes=lesson.duration_minutes
            )
            
            lesson.zoom_link = zoom_meeting.get("join_url")
            lesson.zoom_meeting_id = zoom_meeting.get("id")
            
            self.db.commit()
            self.db.refresh(lesson)
            
            logger.info(f"Zoom meeting created for lesson {lesson_id}: {zoom_meeting.get('id')}")
            
            return {
                "success": True,
                "zoom_link": lesson.zoom_link,
                "zoom_meeting_id": lesson.zoom_meeting_id
            }
            
        except ZoomAdapterError as e:
            logger.error(f"Failed to create Zoom meeting for lesson {lesson_id}: {e}")
            raise LessonServiceError(f"Failed to create Zoom meeting: {str(e)}")
    
    def retry_notification(self, lesson_id: int, reminder_type: str = "24h_before") -> Dict[str, Any]:
        """
        Повторная отправка уведомления для занятия.
        
        Args:
            lesson_id: ID занятия
            reminder_type: Тип напоминания ("24h_before" или "1h_before")
        
        Returns:
            Dict с результатом отправки уведомления
        
        Raises:
            LessonServiceError: Если занятие не найдено
        """
        lesson = self.get_lesson(lesson_id)
        if not lesson:
            raise LessonServiceError(f"Lesson with id {lesson_id} not found")
        
        student = self.db.query(Student).filter(Student.id == lesson.student_id).first()
        if not student:
            raise LessonServiceError(f"Student not found for lesson {lesson_id}")
        
        try:
            datetime_str = lesson.datetime.strftime("%Y-%m-%d %H:%M")
            result = self.notification_adapter.send_lesson_reminder(
                student_id=student.id,
                student_email="dnlkndr@mail.ru",  # Все уведомления на этот email
                lesson_id=lesson.id,
                lesson_datetime=datetime_str,
                reminder_type=reminder_type
            )
            
            # Обновляем отметку о отправленном напоминании
            if reminder_type == "24h_before":
                lesson.reminder_24h_sent = datetime.now()
            elif reminder_type == "1h_before":
                lesson.reminder_1h_sent = datetime.now()
            
            self.db.commit()
            
            logger.info(f"Notification sent for lesson {lesson_id}, type: {reminder_type}")
            
            return {
                "success": True,
                "notification_id": result.get("notification_id"),
                "sent_at": result.get("sent_at")
            }
            
        except NotificationAdapterError as e:
            logger.error(f"Failed to send notification for lesson {lesson_id}: {e}")
            raise LessonServiceError(f"Failed to send notification: {str(e)}")


