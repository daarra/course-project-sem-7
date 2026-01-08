"""
Скрипт для заполнения базы данных тестовыми данными.
"""
from database import init_db, get_db, Base
from models.models import Teacher, Student, Lesson, LessonStatus, Payment, PaymentStatus, PaymentMethod, User, UserRole
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
import bcrypt

# Для генерации паролей для пользователей (используем bcrypt напрямую)
def hash_password(password: str) -> str:
    """Хеширование пароля с использованием bcrypt."""
    password_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')

# Инициализация БД
engine, SessionLocal = init_db()
Base.metadata.create_all(bind=engine)

def create_test_data():
    """Создание тестовых данных."""
    db: Session = SessionLocal()
    try:
        # Очистка существующих данных (опционально, можно закомментировать)
        print("Очистка существующих данных...")
        db.query(Payment).delete()
        db.query(Lesson).delete()
        db.query(Student).delete()
        db.query(Teacher).delete()
        db.query(User).delete()
        db.commit()
        print("Создание преподавателей...")
        teachers = [
            Teacher(full_name="Иванова Анна Петровна", email="anna.ivanova@school.ru", phone="+7 (999) 123-45-67", specialization="General English, IELTS", experience_years=5),
            Teacher(full_name="Петров Михаил Сергеевич", email="mikhail.petrov@school.ru", phone="+7 (999) 234-56-78", specialization="Business English, TOEFL", experience_years=8),
        ]
        for teacher in teachers:
            db.add(teacher)
        db.commit()
        print(f"Создано {len(teachers)} преподавателей")
        print("Создание учеников...")
        students = [
            Student(full_name="Кузнецов Дмитрий Александрович", email="dmitry.kuznetsov@email.com", phone="+7 (999) 111-22-33", english_level="B1"),
            Student(full_name="Волкова Мария Игоревна", email="maria.volkova@email.com", phone="+7 (999) 222-33-44", english_level="A2"),
            Student(full_name="Новиков Алексей Дмитриевич", email="alexey.novikov@email.com", phone="+7 (999) 333-44-55", english_level="B2"),
            Student(full_name="Соколова Екатерина Андреевна", email="ekaterina.sokolova@email.com", phone="+7 (999) 444-55-66", english_level="A1"),
        ]
        for student in students:
            db.add(student)
        db.commit()
        print(f"Создано {len(students)} учеников")
        # Обновляем объекты из БД для получения ID
        for teacher in teachers:
            db.refresh(teacher)
        for student in students:
            db.refresh(student)
        print("Создание пользователей (auth)...")
        users = [
            User(username="admin", email="admin@demo.com", hashed_password=hash_password("admin123"), role=UserRole.ADMIN),
            User(username="teacher", email="teacher@demo.com", hashed_password=hash_password("teacher123"), role=UserRole.TEACHER, related_teacher_id=teachers[0].id),  # Иванова Анна Петровна
            User(username="teacher2", email="teacher2@demo.com", hashed_password=hash_password("teacher123"), role=UserRole.TEACHER, related_teacher_id=teachers[1].id),  # Петров Михаил Сергеевич
            User(username="student", email="student@demo.com", hashed_password=hash_password("student123"), role=UserRole.STUDENT, related_student_id=students[0].id),  # Кузнецов Дмитрий Александрович
            User(username="student2", email="student2@demo.com", hashed_password=hash_password("student123"), role=UserRole.STUDENT, related_student_id=students[1].id),  # Волкова Мария Игоревна
        ]
        for user in users:
            db.add(user)
        db.commit()
        print(f"Создано {len(users)} auth пользователей (с паролями)")
        print("Создание занятий...")
        now = datetime.now().replace(second=0, microsecond=0)
        # Создаем больше занятий с разными статусами и датами
        lessons = [
            # Будущие занятия (запланировано)
            Lesson(teacher_id=teachers[0].id, student_id=students[0].id, datetime=now + timedelta(days=1, hours=14), duration_minutes=60, topic="Speaking Practice - Present Tenses", status=LessonStatus.PLANNED),
            Lesson(teacher_id=teachers[0].id, student_id=students[1].id, datetime=now + timedelta(days=2, hours=16), duration_minutes=60, topic="Grammar - Past Simple", status=LessonStatus.PLANNED),
            Lesson(teacher_id=teachers[0].id, student_id=students[2].id, datetime=now + timedelta(days=3, hours=10), duration_minutes=60, topic="Vocabulary - Travel", status=LessonStatus.PLANNED),
            Lesson(teacher_id=teachers[0].id, student_id=students[3].id, datetime=now + timedelta(days=4, hours=15), duration_minutes=90, topic="IELTS Preparation - Reading", status=LessonStatus.PLANNED),
            Lesson(teacher_id=teachers[1].id, student_id=students[0].id, datetime=now + timedelta(days=5, hours=11), duration_minutes=60, topic="Business English - Meetings", status=LessonStatus.PLANNED),
            Lesson(teacher_id=teachers[1].id, student_id=students[1].id, datetime=now + timedelta(days=6, hours=17), duration_minutes=60, topic="TOEFL - Listening Practice", status=LessonStatus.PLANNED),
            Lesson(teacher_id=teachers[1].id, student_id=students[2].id, datetime=now + timedelta(days=7, hours=13), duration_minutes=90, topic="Business English - Presentations", status=LessonStatus.PLANNED),
            # Прошедшие занятия (проведено)
            Lesson(teacher_id=teachers[0].id, student_id=students[0].id, datetime=now - timedelta(days=7, hours=14), duration_minutes=60, topic="IELTS Preparation - Writing Task 1", status=LessonStatus.COMPLETED),
            Lesson(teacher_id=teachers[0].id, student_id=students[1].id, datetime=now - timedelta(days=5, hours=16), duration_minutes=60, topic="Grammar - Present Perfect", status=LessonStatus.COMPLETED),
            Lesson(teacher_id=teachers[0].id, student_id=students[2].id, datetime=now - timedelta(days=3, hours=10), duration_minutes=60, topic="Speaking - Job Interview", status=LessonStatus.COMPLETED),
            Lesson(teacher_id=teachers[1].id, student_id=students[0].id, datetime=now - timedelta(days=4, hours=14), duration_minutes=60, topic="Business English - Emails", status=LessonStatus.COMPLETED),
            Lesson(teacher_id=teachers[1].id, student_id=students[3].id, datetime=now - timedelta(days=2, hours=12), duration_minutes=90, topic="TOEFL - Speaking Practice", status=LessonStatus.COMPLETED),
            # Отмененные и перенесенные занятия
            Lesson(teacher_id=teachers[0].id, student_id=students[3].id, datetime=now - timedelta(days=6, hours=15), duration_minutes=60, topic="Basic Vocabulary - Daily Life", status=LessonStatus.CANCELLED),
            Lesson(teacher_id=teachers[1].id, student_id=students[2].id, datetime=now - timedelta(days=8, hours=13), duration_minutes=60, topic="Business English - Negotiations", status=LessonStatus.POSTPONED),
            Lesson(teacher_id=teachers[1].id, student_id=students[1].id, datetime=now + timedelta(days=8, hours=17), duration_minutes=60, topic="Grammar - Future Tenses", status=LessonStatus.POSTPONED),
        ]
        for lesson in lessons:
            db.add(lesson)
        db.commit()
        print(f"Создано {len(lessons)} занятий")
        # Обновляем объекты из БД для получения ID
        for lesson in lessons:
            db.refresh(lesson)
        print("Создание оплат...")
        # Создаем оплаты для некоторых проведенных занятий
        completed_lessons = [l for l in lessons if l.status == LessonStatus.COMPLETED]
        payments = [
            Payment(lesson_id=completed_lessons[0].id, student_id=completed_lessons[0].student_id, amount=1500.00, payment_date=completed_lessons[0].datetime - timedelta(hours=2), payment_method=PaymentMethod.CARD, status=PaymentStatus.PAID),
            Payment(lesson_id=completed_lessons[1].id, student_id=completed_lessons[1].student_id, amount=1200.00, payment_date=completed_lessons[1].datetime - timedelta(hours=1), payment_method=PaymentMethod.TRANSFER, status=PaymentStatus.PAID),
            Payment(lesson_id=completed_lessons[2].id, student_id=completed_lessons[2].student_id, amount=1500.00, payment_date=completed_lessons[2].datetime - timedelta(days=1), payment_method=PaymentMethod.CARD, status=PaymentStatus.PAID),
            Payment(lesson_id=completed_lessons[3].id, student_id=completed_lessons[3].student_id, amount=1800.00, payment_date=completed_lessons[3].datetime - timedelta(hours=3), payment_method=PaymentMethod.CASH, status=PaymentStatus.PAID),
        ]
        for payment in payments:
            db.add(payment)
        db.commit()
        print(f"Создано {len(payments)} оплат")
        print("\n✅ Тестовые данные успешно созданы!")
        print(f"\nПреподаватели: {len(teachers)}")
        print(f"Ученики: {len(students)}")
        print(f"Auth-пользователи: {len(users)}")
        print(f"Занятия: {len(lessons)}")
        print(f"Оплаты: {len(payments)}")
    except Exception as e:
        db.rollback()
        print(f"❌ Ошибка при создании данных: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    print("Заполнение базы данных тестовыми данными...")
    create_test_data()

