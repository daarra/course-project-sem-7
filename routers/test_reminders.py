"""
Тестовый эндпоинт для проверки работы планировщика напоминаний.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone

from database import get_db
from models.models import Lesson, LessonStatus, Student, Teacher
from tasks.reminder_scheduler import ReminderScheduler
from routers.auth import get_current_user
from models.models import User

router = APIRouter(prefix="/test", tags=["test"])


@router.post("/reminders/check")
async def test_check_reminders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Тестовый endpoint для ручной проверки работы планировщика напоминаний.
    Только для администраторов.
    """
    # Проверяем, что пользователь - администратор
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ запрещен. Только для администраторов.")
    
    try:
        scheduler = ReminderScheduler()
        
        # Получаем информацию о занятиях до проверки
        now_utc = datetime.now(timezone.utc)
        time_1h_min = now_utc + timedelta(minutes=50)
        time_1h_max = now_utc + timedelta(minutes=70)
        
        lessons_before = db.query(Lesson).filter(
            Lesson.status == LessonStatus.PLANNED,
            Lesson.datetime >= time_1h_min,
            Lesson.datetime <= time_1h_max,
            Lesson.reminder_1h_sent.is_(None)
        ).count()
        
        # Запускаем проверку
        scheduler.check_and_send_reminders()
        
        # Получаем информацию о занятиях после проверки
        lessons_after = db.query(Lesson).filter(
            Lesson.status == LessonStatus.PLANNED,
            Lesson.datetime >= time_1h_min,
            Lesson.datetime <= time_1h_max,
            Lesson.reminder_1h_sent.is_(None)
        ).count()
        
        # Находим занятия, которым было отправлено напоминание
        lessons_sent = db.query(Lesson).filter(
            Lesson.status == LessonStatus.PLANNED,
            Lesson.datetime >= time_1h_min,
            Lesson.datetime <= time_1h_max,
            Lesson.reminder_1h_sent.isnot(None)
        ).all()
        
        return {
            "status": "success",
            "message": "Проверка напоминаний выполнена",
            "current_time_utc": now_utc.isoformat(),
            "lessons_found_before": lessons_before,
            "lessons_after": lessons_after,
            "reminders_sent": len(lessons_sent),
            "lessons_with_sent_reminders": [
                {
                    "id": lesson.id,
                    "topic": lesson.topic,
                    "datetime": lesson.datetime.isoformat(),
                    "reminder_1h_sent": lesson.reminder_1h_sent.isoformat() if lesson.reminder_1h_sent else None
                }
                for lesson in lessons_sent
            ]
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при проверке напоминаний: {str(e)}")


@router.post("/reminders/create-test-lesson")
async def create_test_lesson_for_reminders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Создает тестовое занятие для проверки напоминаний (через ~55 минут).
    Только для администраторов.
    """
    # Проверяем, что пользователь - администратор
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ запрещен. Только для администраторов.")
    
    try:
        # Находим первого ученика
        student = db.query(Student).first()
        if not student:
            raise HTTPException(status_code=404, detail="Не найден ни один ученик в базе данных")
        
        # Находим первого преподавателя
        teacher = db.query(Teacher).first()
        if not teacher:
            raise HTTPException(status_code=404, detail="Не найден ни один преподаватель в базе данных")
        
        # Создаем занятие через 55 минут (в окне 50-70 минут для напоминания за 1 час)
        now_utc = datetime.now(timezone.utc)
        lesson_datetime = now_utc + timedelta(minutes=55)
        
        # Создаем занятие
        test_lesson = Lesson(
            teacher_id=teacher.id,
            student_id=student.id,
            datetime=lesson_datetime,
            duration_minutes=60,
            topic="Тестовое занятие для проверки напоминаний",
            status=LessonStatus.PLANNED,
            reminder_24h_sent=None,
            reminder_1h_sent=None
        )
        
        db.add(test_lesson)
        db.commit()
        db.refresh(test_lesson)
        
        return {
            "status": "success",
            "message": "Тестовое занятие создано",
            "lesson": {
                "id": test_lesson.id,
                "topic": test_lesson.topic,
                "datetime": test_lesson.datetime.isoformat(),
                "student_id": test_lesson.student_id,
                "teacher_id": test_lesson.teacher_id,
                "reminder_1h_sent": test_lesson.reminder_1h_sent.isoformat() if test_lesson.reminder_1h_sent else None
            },
            "time_until_lesson_minutes": 55,
            "note": "Напоминание за 1 час должно быть отправлено в течение 5-10 минут"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка при создании тестового занятия: {str(e)}")





