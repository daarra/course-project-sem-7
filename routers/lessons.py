"""
Роутер для управления занятиями.
Обеспечивает CRUD операции и интеграцию с Zoom и Notification Service.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import logging

from database import get_db
from schemas.schemas import LessonCreate, LessonUpdate, LessonResponse
from services import LessonService, LessonServiceError, UnauthorizedAccessError
from models.models import LessonStatus
from routers.auth import get_current_user
from models.models import User

router = APIRouter(prefix="/api/lessons", tags=["Lessons"])
logger = logging.getLogger(__name__)


@router.get("", response_model=List[LessonResponse])
async def get_lessons(
    teacher_id: Optional[int] = Query(None, description="Фильтр по ID преподавателя"),
    student_id: Optional[int] = Query(None, description="Фильтр по ID ученика"),
    start_date: Optional[datetime] = Query(None, description="Фильтр по начальной дате"),
    status: Optional[LessonStatus] = Query(None, description="Фильтр по статусу"),
    skip: int = Query(0, ge=0, description="Количество пропускаемых записей"),
    limit: int = Query(100, ge=1, le=1000, description="Максимальное количество записей"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Получение списка занятий с фильтрацией.
    
    Автоматическая фильтрация по роли пользователя:
    - Преподаватель видит только свои занятия
    - Ученик видит только свои занятия
    - Администратор видит все занятия
    
    Поддерживаемые фильтры:
    - teacher_id: фильтр по преподавателю (только для админа)
    - student_id: фильтр по ученику (только для админа)
    - start_date: занятия начиная с этой даты
    - status: фильтр по статусу занятия
    """
    from models.models import Lesson, Teacher, Student, UserRole
    
    # Используем join для получения имен
    query = db.query(
        Lesson,
        Teacher.full_name.label('teacher_name'),
        Student.full_name.label('student_name')
    ).join(Teacher, Lesson.teacher_id == Teacher.id)\
     .join(Student, Lesson.student_id == Student.id)
    
    # Автоматическая фильтрация по роли пользователя (безопасность на уровне бэкенда)
    if current_user.role == UserRole.TEACHER:
        if not current_user.related_teacher_id:
            raise HTTPException(
                status_code=400,
                detail="У преподавателя не указан связанный ID преподавателя"
            )
        # Преподаватель видит только свои занятия
        query = query.filter(Lesson.teacher_id == current_user.related_teacher_id)
        # Преподаватель не может использовать фильтры teacher_id/student_id
        if teacher_id and teacher_id != current_user.related_teacher_id:
            raise HTTPException(
                status_code=403, 
                detail="Преподаватель может просматривать только свои занятия"
            )
    elif current_user.role == UserRole.STUDENT:
        if not current_user.related_student_id:
            raise HTTPException(
                status_code=400,
                detail="У ученика не указан связанный ID ученика"
            )
        # Ученик видит только свои занятия
        query = query.filter(Lesson.student_id == current_user.related_student_id)
        # Ученик не может использовать фильтры teacher_id/student_id
        if student_id and student_id != current_user.related_student_id:
            raise HTTPException(
                status_code=403, 
                detail="Ученик может просматривать только свои занятия"
            )
    else:
        # Администратор видит все занятия и может использовать фильтры
        if teacher_id:
            query = query.filter(Lesson.teacher_id == teacher_id)
        if student_id:
            query = query.filter(Lesson.student_id == student_id)
    if start_date:
        query = query.filter(Lesson.datetime >= start_date)
    if status:
        query = query.filter(Lesson.status == status)
    
    # Сортируем занятия: ближайшие сначала (по возрастанию даты)
    # Будущие занятия идут первыми, затем прошедшие
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    results = query.order_by(
        Lesson.datetime.asc()  # Сортируем по возрастанию - ближайшие сначала
    ).offset(skip).limit(limit).all()
    
    # Преобразуем результаты в словари с именами
    lessons = []
    for lesson, teacher_name, student_name in results:
        lesson_dict = {
            "id": lesson.id,
            "teacher_id": lesson.teacher_id,
            "student_id": lesson.student_id,
            "datetime": lesson.datetime,
            "duration_minutes": lesson.duration_minutes,
            "topic": lesson.topic,
            "status": lesson.status,
            "zoom_link": lesson.zoom_link,
            "zoom_meeting_id": lesson.zoom_meeting_id,
            "reminder_24h_sent": lesson.reminder_24h_sent,
            "reminder_1h_sent": lesson.reminder_1h_sent,
            "created_at": lesson.created_at,
            "updated_at": lesson.updated_at,
            "teacher_name": teacher_name,
            "student_name": student_name,
        }
        lessons.append(lesson_dict)
    
    return lessons


@router.get("/{lesson_id}", response_model=LessonResponse)
async def get_lesson(
    lesson_id: int,
    db: Session = Depends(get_db)
):
    """Получение занятия по ID."""
    lesson_service = LessonService(db)
    lesson = lesson_service.get_lesson(lesson_id)
    
    if not lesson:
        raise HTTPException(status_code=404, detail=f"Lesson with id {lesson_id} not found")
    
    return lesson


@router.post("", response_model=LessonResponse, status_code=201)
async def create_lesson(
    lesson_data: LessonCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Создание нового занятия (с проверкой прав доступа).
    
    Автоматически:
    - Создает Zoom конференцию
    - Отправляет напоминание ученику (если до занятия > 24 часов)
    
    Проверки:
    - Преподаватель может создать занятие только для себя
    - Дата занятия не может быть в прошлом
    - Длительность занятия должна быть 15-180 минут
    
    При ошибках интеграции занятие все равно создается с предупреждениями.
    """
    lesson_service = LessonService(db)
    
    try:
        logger.info(f"Creating lesson for user {current_user.id} ({current_user.role}) with data: teacher_id={lesson_data.teacher_id}, student_id={lesson_data.student_id}, datetime={lesson_data.datetime}")
        
        result = lesson_service.create_lesson(
            lesson_data,
            user_id=current_user.id,
            user_role=current_user.role
        )
        
        logger.info(f"Lesson created successfully with id: {result.get('id')}")
        
        # Получаем созданное занятие для ответа
        lesson = lesson_service.get_lesson(result["id"])
        
        if not lesson:
            logger.error(f"Lesson with id {result['id']} not found after creation")
            raise HTTPException(status_code=500, detail="Lesson was created but could not be retrieved")
        
        # Преобразуем в словарь с именами для ответа
        from models.models import Lesson, Teacher, Student
        lesson_with_names = db.query(
            Lesson,
            Teacher.full_name.label('teacher_name'),
            Student.full_name.label('student_name')
        ).join(Teacher, Lesson.teacher_id == Teacher.id)\
         .join(Student, Lesson.student_id == Student.id)\
         .filter(Lesson.id == result["id"]).first()
        
        if not lesson_with_names:
            raise HTTPException(status_code=404, detail=f"Lesson not found")
        
        lesson_obj, teacher_name, student_name = lesson_with_names
        
        lesson_dict = {
            "id": lesson_obj.id,
            "teacher_id": lesson_obj.teacher_id,
            "student_id": lesson_obj.student_id,
            "datetime": lesson_obj.datetime,
            "duration_minutes": lesson_obj.duration_minutes,
            "topic": lesson_obj.topic,
            "status": lesson_obj.status,
            "zoom_link": lesson_obj.zoom_link,
            "zoom_meeting_id": lesson_obj.zoom_meeting_id,
            "reminder_24h_sent": lesson_obj.reminder_24h_sent,
            "reminder_1h_sent": lesson_obj.reminder_1h_sent,
            "created_at": lesson_obj.created_at,
            "updated_at": lesson_obj.updated_at,
            "teacher_name": teacher_name,
            "student_name": student_name,
        }
        
        return lesson_dict
        
    except UnauthorizedAccessError as e:
        logger.warning(f"Unauthorized access attempt: {e}")
        raise HTTPException(status_code=403, detail=str(e))
    except LessonServiceError as e:
        logger.error(f"Lesson service error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"Unexpected error creating lesson: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.put("/{lesson_id}", response_model=LessonResponse)
async def update_lesson(
    lesson_id: int,
    lesson_update: LessonUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Обновление занятия (как в Java версии - с проверкой авторизации).
    
    Пользователь должен быть либо преподавателем, либо учеником урока, либо ADMIN.
    """
    from models.models import Lesson, Teacher, Student
    
    # Логируем входящие данные для отладки
    try:
        update_dict = lesson_update.model_dump(exclude_unset=True) if hasattr(lesson_update, 'model_dump') else lesson_update.dict(exclude_unset=True)
        logger.info(f"Updating lesson {lesson_id} by user {current_user.id} ({current_user.role}) with data: {update_dict}")
    except Exception as e:
        logger.warning(f"Could not log update data: {e}")
        logger.info(f"Raw lesson_update: {lesson_update}")
    
    lesson_service = LessonService(db)
    
    try:
        # Парсим datetime из строки, если он передан
        update_data = lesson_update.model_dump(exclude_unset=True)
        
        if 'datetime' in update_data and isinstance(update_data['datetime'], str):
            try:
                # Парсим ISO строку (например, "2025-12-26T14:02:00.000Z")
                datetime_str = update_data['datetime']
                if datetime_str.endswith('Z'):
                    datetime_str = datetime_str[:-1] + '+00:00'
                parsed_datetime = datetime.fromisoformat(datetime_str.replace('Z', '+00:00'))
                update_data['datetime'] = parsed_datetime
            except (ValueError, AttributeError) as e:
                raise HTTPException(status_code=400, detail=f"Некорректный формат даты и времени: {e}")
        
        # Передаем данные напрямую в сервис (он сам обработает datetime)
        # Создаем временный объект с правильными типами для сервиса
        from models.models import LessonStatus
        
        # Преобразуем данные для сервиса
        service_data = {}
        if 'datetime' in update_data:
            service_data['datetime'] = update_data['datetime']  # Теперь это datetime объект
        if 'duration_minutes' in update_data:
            service_data['duration_minutes'] = update_data['duration_minutes']
        if 'topic' in update_data:
            service_data['topic'] = update_data['topic']
        if 'status' in update_data:
            # Преобразуем строку статуса в enum, если нужно
            if isinstance(update_data['status'], str):
                service_data['status'] = LessonStatus(update_data['status'])
            else:
                service_data['status'] = update_data['status']
        
        # Создаем LessonUpdate объект с datetime объектом для сервиса
        # Используем временный класс, чтобы обойти проблему Pydantic
        class TempLessonUpdate:
            def __init__(self, **kwargs):
                self.datetime = kwargs.get('datetime')
                self.duration_minutes = kwargs.get('duration_minutes')
                self.topic = kwargs.get('topic')
                self.status = kwargs.get('status')
        
        lesson_update_for_service = TempLessonUpdate(**service_data)
        
        # Обновляем с проверкой авторизации
        lesson = lesson_service.update_lesson(
            lesson_id, 
            lesson_update_for_service,
            user_id=current_user.id,
            user_role=current_user.role
        )
        
        # Получаем занятие с именами преподавателя и ученика для ответа
        lesson_with_names = db.query(
            Lesson,
            Teacher.full_name.label('teacher_name'),
            Student.full_name.label('student_name')
        ).join(Teacher, Lesson.teacher_id == Teacher.id)\
         .join(Student, Lesson.student_id == Student.id)\
         .filter(Lesson.id == lesson_id).first()
        
        if not lesson_with_names:
            raise HTTPException(status_code=404, detail=f"Lesson with id {lesson_id} not found")
        
        lesson_obj, teacher_name, student_name = lesson_with_names
        
        # Создаем словарь для ответа (как в get_lessons)
        lesson_dict = {
            "id": lesson_obj.id,
            "teacher_id": lesson_obj.teacher_id,
            "student_id": lesson_obj.student_id,
            "datetime": lesson_obj.datetime,
            "duration_minutes": lesson_obj.duration_minutes,
            "topic": lesson_obj.topic,
            "status": lesson_obj.status,
            "zoom_link": lesson_obj.zoom_link,
            "zoom_meeting_id": lesson_obj.zoom_meeting_id,
            "reminder_24h_sent": lesson_obj.reminder_24h_sent,
            "reminder_1h_sent": lesson_obj.reminder_1h_sent,
            "created_at": lesson_obj.created_at,
            "updated_at": lesson_obj.updated_at,
            "teacher_name": teacher_name,
            "student_name": student_name,
        }
        
        return lesson_dict
    except UnauthorizedAccessError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except LessonServiceError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"Ошибка обновления занятия: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.patch("/{lesson_id}/status", response_model=LessonResponse)
async def update_lesson_status(
    lesson_id: int,
    status: LessonStatus,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Изменение статуса занятия (с проверкой авторизации)."""
    lesson_service = LessonService(db)
    
    try:
        lesson_update = LessonUpdate(status=status)
        lesson = lesson_service.update_lesson(
            lesson_id, 
            lesson_update,
            user_id=current_user.id,
            user_role=current_user.role
        )
        return lesson
    except UnauthorizedAccessError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except LessonServiceError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.delete("/{lesson_id}", status_code=204)
async def delete_lesson(
    lesson_id: int,
    send_notification: bool = Query(True, description="Отправить уведомление об отмене"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Отмена/удаление занятия (с проверкой прав доступа).
    
    Автоматически:
    - Удаляет Zoom конференцию (если была создана)
    - Отправляет уведомление ученику об отмене (если send_notification=True)
    
    Пользователь может отменить только свои занятия (преподаватель - свои, ученик - свои, админ - все).
    """
    lesson_service = LessonService(db)
    
    try:
        lesson_service.cancel_lesson(
            lesson_id, 
            send_notification=send_notification,
            user_id=current_user.id,
            user_role=current_user.role
        )
        return None
    except UnauthorizedAccessError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except LessonServiceError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error cancelling lesson: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.post("/{lesson_id}/retry-zoom")
async def retry_zoom_creation(
    lesson_id: int,
    db: Session = Depends(get_db)
):
    """Повторная попытка создания Zoom конференции для занятия."""
    lesson_service = LessonService(db)
    
    try:
        result = lesson_service.retry_zoom_creation(lesson_id)
        return result
    except LessonServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.post("/{lesson_id}/retry-notification")
async def retry_notification(
    lesson_id: int,
    reminder_type: str = Query("24h_before", description="Тип напоминания: 24h_before или 1h_before"),
    db: Session = Depends(get_db)
):
    """Повторная отправка уведомления для занятия."""
    lesson_service = LessonService(db)
    
    if reminder_type not in ["24h_before", "1h_before"]:
        raise HTTPException(status_code=400, detail="reminder_type must be '24h_before' or '1h_before'")
    
    try:
        result = lesson_service.retry_notification(lesson_id, reminder_type)
        return result
    except LessonServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

