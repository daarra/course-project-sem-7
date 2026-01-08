"""
SQLAlchemy модели базы данных.
Соответствуют концептуальной модели из ЛР5.
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SQLEnum, Float, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from database import Base


class LessonStatus(str, enum.Enum):
    """Статусы занятия."""
    PLANNED = "запланировано"
    COMPLETED = "проведено"
    CANCELLED = "отменено"
    POSTPONED = "перенесено"


class PaymentStatus(str, enum.Enum):
    """Статусы оплаты."""
    PENDING = "ожидается"
    PAID = "оплачено"
    CANCELLED = "отменено"


class PaymentMethod(str, enum.Enum):
    """Способы оплаты."""
    CARD = "карта"
    TRANSFER = "перевод"
    CASH = "наличные"


class UserRole(str, enum.Enum):
    """Роли пользователей."""
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class User(Base):
    """Пользователь системы (для авторизации)."""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, index=True, nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(SQLEnum(UserRole), nullable=False)
    
    # Связи с преподавателем или учеником (опционально)
    related_teacher_id = Column(Integer, ForeignKey("teachers.id"), nullable=True)
    related_student_id = Column(Integer, ForeignKey("students.id"), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships будут определены после объявления классов Teacher и Student


class Teacher(Base):
    """Преподаватель."""
    __tablename__ = "teachers"
    
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(50), nullable=True)
    specialization = Column(String(255), nullable=True)
    experience_years = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    lessons = relationship("Lesson", back_populates="teacher", cascade="all, delete-orphan")


class Student(Base):
    """Ученик."""
    __tablename__ = "students"
    
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(50), nullable=True)
    registration_date = Column(DateTime(timezone=True), server_default=func.now())
    english_level = Column(String(50), nullable=True)  # например: A1, A2, B1, B2, C1, C2
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    lessons = relationship("Lesson", back_populates="student", cascade="all, delete-orphan")
    payments = relationship("Payment", back_populates="student", cascade="all, delete-orphan")


class Lesson(Base):
    """Занятие - центральная сущность системы."""
    __tablename__ = "lessons"
    
    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("teachers.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    datetime = Column(DateTime(timezone=True), nullable=False, index=True)
    duration_minutes = Column(Integer, nullable=False, default=60)
    topic = Column(String(500), nullable=True)
    status = Column(SQLEnum(LessonStatus), nullable=False, default=LessonStatus.PLANNED, index=True)
    
    # Zoom интеграция
    zoom_link = Column(String(500), nullable=True)
    zoom_meeting_id = Column(String(255), nullable=True)
    
    # Напоминания
    reminder_24h_sent = Column(DateTime(timezone=True), nullable=True)
    reminder_1h_sent = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    teacher = relationship("Teacher", back_populates="lessons")
    student = relationship("Student", back_populates="lessons")
    payments = relationship("Payment", back_populates="lesson", cascade="all, delete-orphan")


class Payment(Base):
    """Оплата занятия."""
    __tablename__ = "payments"
    
    id = Column(Integer, primary_key=True, index=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    amount = Column(Float, nullable=False)
    payment_date = Column(DateTime(timezone=True), nullable=False)
    payment_method = Column(SQLEnum(PaymentMethod), nullable=False)
    status = Column(SQLEnum(PaymentStatus), nullable=False, default=PaymentStatus.PENDING, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    lesson = relationship("Lesson", back_populates="payments")
    student = relationship("Student", back_populates="payments")

