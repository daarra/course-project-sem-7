"""
Тестовый скрипт для проверки работы планировщика напоминаний.
Создает тестовое занятие и проверяет отправку напоминаний.
"""
import sys
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

# Импортируем необходимые модули
from database import get_db, engine
from models.models import Lesson, LessonStatus, Student, Teacher, User
from tasks.reminder_scheduler import ReminderScheduler

def create_test_lesson_for_1h_reminder(db: Session):
    """Создает тестовое занятие, для которого должно отправиться напоминание за 1 час."""
    print("\n" + "="*60)
    print("📅 СОЗДАНИЕ ТЕСТОВОГО ЗАНЯТИЯ ДЛЯ НАПОМИНАНИЯ ЗА 1 ЧАС")
    print("="*60)
    
    # Находим первого ученика
    student = db.query(Student).first()
    if not student:
        print("❌ Ошибка: не найден ни один ученик в базе данных")
        return None
    
    # Находим первого преподавателя
    teacher = db.query(Teacher).first()
    if not teacher:
        print("❌ Ошибка: не найден ни один преподаватель в базе данных")
        return None
    
    print(f"✅ Найден ученик: {student.full_name} (ID: {student.id})")
    print(f"✅ Найден преподаватель: {teacher.full_name} (ID: {teacher.id})")
    
    # Создаем занятие через 55 минут (в окне 50-70 минут для напоминания за 1 час)
    now_utc = datetime.now(timezone.utc)
    lesson_datetime = now_utc + timedelta(minutes=55)
    
    print(f"\n📌 Текущее время (UTC): {now_utc.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"📌 Время занятия: {lesson_datetime.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"📌 До занятия осталось: ~55 минут")
    
    # Создаем занятие
    test_lesson = Lesson(
        teacher_id=teacher.id,
        student_id=student.id,
        datetime=lesson_datetime,
        duration_minutes=60,
        topic="Тестовое занятие для проверки напоминаний",
        status=LessonStatus.PLANNED,
        reminder_24h_sent=None,  # Не отправляли 24ч напоминание
        reminder_1h_sent=None    # Не отправляли 1ч напоминание
    )
    
    db.add(test_lesson)
    db.commit()
    db.refresh(test_lesson)
    
    print(f"\n✅ Создано тестовое занятие:")
    print(f"   ID: {test_lesson.id}")
    print(f"   Тема: {test_lesson.topic}")
    print(f"   Время: {test_lesson.datetime.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"   reminder_24h_sent: {test_lesson.reminder_24h_sent}")
    print(f"   reminder_1h_sent: {test_lesson.reminder_1h_sent}")
    
    return test_lesson


def create_test_lesson_for_24h_reminder(db: Session):
    """Создает тестовое занятие, для которого должно отправиться напоминание за 24 часа."""
    print("\n" + "="*60)
    print("📅 СОЗДАНИЕ ТЕСТОВОГО ЗАНЯТИЯ ДЛЯ НАПОМИНАНИЯ ЗА 24 ЧАСА")
    print("="*60)
    
    # Находим первого ученика
    student = db.query(Student).first()
    if not student:
        print("❌ Ошибка: не найден ни один ученик в базе данных")
        return None
    
    # Находим первого преподавателя
    teacher = db.query(Teacher).first()
    if not teacher:
        print("❌ Ошибка: не найден ни один преподаватель в базе данных")
        return None
    
    print(f"✅ Найден ученик: {student.full_name} (ID: {student.id})")
    print(f"✅ Найден преподаватель: {teacher.full_name} (ID: {teacher.id})")
    
    # Создаем занятие через 24 часа (в окне 23-25 часов для напоминания за 24 часа)
    now_utc = datetime.now(timezone.utc)
    lesson_datetime = now_utc + timedelta(hours=24)
    
    print(f"\n📌 Текущее время (UTC): {now_utc.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"📌 Время занятия: {lesson_datetime.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"📌 До занятия осталось: ~24 часа")
    
    # Создаем занятие
    test_lesson = Lesson(
        teacher_id=teacher.id,
        student_id=student.id,
        datetime=lesson_datetime,
        duration_minutes=60,
        topic="Тестовое занятие для проверки 24ч напоминаний",
        status=LessonStatus.PLANNED,
        reminder_24h_sent=None,  # Не отправляли 24ч напоминание
        reminder_1h_sent=None    # Не отправляли 1ч напоминание
    )
    
    db.add(test_lesson)
    db.commit()
    db.refresh(test_lesson)
    
    print(f"\n✅ Создано тестовое занятие:")
    print(f"   ID: {test_lesson.id}")
    print(f"   Тема: {test_lesson.topic}")
    print(f"   Время: {test_lesson.datetime.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"   reminder_24h_sent: {test_lesson.reminder_24h_sent}")
    print(f"   reminder_1h_sent: {test_lesson.reminder_1h_sent}")
    
    return test_lesson


def test_reminder_scheduler():
    """Тестирует работу планировщика напоминаний."""
    print("\n" + "="*60)
    print("🧪 ТЕСТИРОВАНИЕ ПЛАНИРОВЩИКА НАПОМИНАНИЙ")
    print("="*60)
    
    db = next(get_db())
    
    try:
        # Создаем тестовое занятие для 1ч напоминания
        test_lesson_1h = create_test_lesson_for_1h_reminder(db)
        if not test_lesson_1h:
            print("❌ Не удалось создать тестовое занятие для 1ч напоминания")
            return
        
        print("\n" + "-"*60)
        print("⏰ ЗАПУСК ПРОВЕРКИ НАПОМИНАНИЙ")
        print("-"*60)
        
        # Создаем экземпляр планировщика
        scheduler = ReminderScheduler()
        
        # Вызываем проверку напоминаний вручную
        print("\n🔄 Вызываем check_and_send_reminders()...")
        scheduler.check_and_send_reminders()
        
        print("\n✅ Проверка завершена. Проверяем результаты...")
        
        # Обновляем данные занятия из БД
        db.refresh(test_lesson_1h)
        
        print("\n" + "-"*60)
        print("📊 РЕЗУЛЬТАТЫ ПРОВЕРКИ")
        print("-"*60)
        print(f"\nЗанятие ID {test_lesson_1h.id}:")
        print(f"  reminder_24h_sent: {test_lesson_1h.reminder_24h_sent}")
        print(f"  reminder_1h_sent: {test_lesson_1h.reminder_1h_sent}")
        
        if test_lesson_1h.reminder_1h_sent:
            print("\n✅ УСПЕХ! Напоминание за 1 час было отправлено!")
            print(f"   Время отправки: {test_lesson_1h.reminder_1h_sent.strftime('%Y-%m-%d %H:%M:%S %Z')}")
        else:
            print("\n⚠️  ВНИМАНИЕ: Напоминание за 1 час НЕ было отправлено.")
            print("   Возможные причины:")
            print("   - Занятие находится вне окна времени (50-70 минут до начала)")
            print("   - Ошибка при отправке email (проверьте логи)")
            print("   - SMTP не настроен или не работает")
        
        # Удаляем тестовое занятие
        print("\n" + "-"*60)
        response = input("Удалить тестовое занятие? (y/n): ").strip().lower()
        if response == 'y':
            db.delete(test_lesson_1h)
            db.commit()
            print("✅ Тестовое занятие удалено")
        else:
            print("ℹ️  Тестовое занятие оставлено в базе (ID: {})".format(test_lesson_1h.id))
        
    except Exception as e:
        print(f"\n❌ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    print("\n" + "="*60)
    print("🚀 ТЕСТ ПЛАНИРОВЩИКА НАПОМИНАНИЙ")
    print("="*60)
    print("\nЭтот скрипт:")
    print("1. Создает тестовое занятие (через ~55 минут)")
    print("2. Запускает проверку напоминаний вручную")
    print("3. Проверяет, было ли отправлено напоминание за 1 час")
    print("\n⚠️  Убедитесь, что:")
    print("   - SMTP настроен в .env файле")
    print("   - База данных содержит учеников и преподавателей")
    print("   - Сервер запущен или подключение к БД работает")
    
    try:
        test_reminder_scheduler()
    except KeyboardInterrupt:
        print("\n\n⚠️  Прервано пользователем")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ КРИТИЧЕСКАЯ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)





