"""
Pydantic схемы для валидации данных API.
"""
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, Union
from datetime import datetime
import re
from models.models import LessonStatus, PaymentStatus, PaymentMethod, UserRole


# Валидация email (более гибкая, чем EmailStr, поддерживает .local и другие домены для тестирования)
def validate_email(email: str) -> str:
    """Валидация email адреса (поддерживает .local для тестирования)."""
    # Паттерн для обычных доменов (минимум 2 символа после точки)
    pattern_standard = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    # Паттерн для .local доменов (для тестирования)
    pattern_local = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.local$'
    
    if not (re.match(pattern_standard, email) or re.match(pattern_local, email)):
        raise ValueError('Invalid email format')
    return email


# ========== User Schemas ==========

class UserBase(BaseModel):
    """Базовая схема пользователя."""
    username: str
    email: str = Field(..., description="Email address")
    role: UserRole
    
    @field_validator('email')
    @classmethod
    def validate_email_field(cls, v: str) -> str:
        return validate_email(v)


class UserCreate(UserBase):
    """Схема для создания пользователя."""
    password: str = Field(..., min_length=6)


class UserResponse(UserBase):
    """Схема ответа с данными пользователя."""
    id: int
    related_teacher_id: Optional[int] = None
    related_student_id: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


# ========== Teacher Schemas ==========

class TeacherBase(BaseModel):
    """Базовая схема преподавателя."""
    full_name: str
    email: str = Field(..., description="Email address")
    phone: Optional[str] = None
    specialization: Optional[str] = None
    experience_years: Optional[int] = None
    
    @field_validator('email')
    @classmethod
    def validate_email_field(cls, v: str) -> str:
        return validate_email(v)


class TeacherCreate(TeacherBase):
    """Схема для создания преподавателя."""
    pass


class TeacherResponse(TeacherBase):
    """Схема ответа с данными преподавателя."""
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


# ========== Student Schemas ==========

class StudentBase(BaseModel):
    """Базовая схема ученика."""
    full_name: str
    email: str = Field(..., description="Email address")
    phone: Optional[str] = None
    english_level: Optional[str] = None
    
    @field_validator('email')
    @classmethod
    def validate_email_field(cls, v: str) -> str:
        return validate_email(v)


class StudentCreate(StudentBase):
    """Схема для создания ученика."""
    pass


class StudentResponse(StudentBase):
    """Схема ответа с данными ученика."""
    id: int
    registration_date: datetime
    created_at: datetime
    
    class Config:
        from_attributes = True


# ========== Lesson Schemas ==========

class LessonBase(BaseModel):
    """Базовая схема занятия."""
    teacher_id: int
    student_id: int
    datetime: datetime
    duration_minutes: int = Field(60, ge=15, le=180, description="Длительность занятия в минутах (15-180)")
    topic: Optional[str] = None


class LessonCreate(LessonBase):
    """Схема для создания занятия."""
    pass


class LessonUpdate(BaseModel):
    """Схема для обновления занятия. Все поля опциональны для частичного обновления.
    
    Примечание: datetime принимается как строка и парсится вручную в роутере
    из-за бага в Pydantic v2.5.0 с Optional[datetime] = None
    """
    datetime: Optional[str] = None  # Принимаем как строку, парсим в роутере
    duration_minutes: Optional[int] = Field(None, ge=15, le=180, description="Длительность занятия в минутах (15-180)")
    topic: Optional[str] = None
    status: Optional[LessonStatus] = None
    
    class Config:
        from_attributes = True


class LessonResponse(LessonBase):
    """Схема ответа с данными занятия."""
    id: int
    status: LessonStatus
    zoom_link: Optional[str] = None
    zoom_meeting_id: Optional[str] = None
    reminder_24h_sent: Optional[datetime] = None
    reminder_1h_sent: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    # Дополнительные поля для удобства отображения
    teacher_name: Optional[str] = None
    student_name: Optional[str] = None
    
    class Config:
        from_attributes = True


# ========== Payment Schemas ==========

class PaymentBase(BaseModel):
    """Базовая схема оплаты."""
    lesson_id: int
    amount: float = Field(..., gt=0)
    payment_method: PaymentMethod
    status: PaymentStatus = PaymentStatus.PENDING
    payment_date: datetime


class PaymentCreate(PaymentBase):
    """Схема для создания оплаты."""
    pass


class PaymentUpdate(BaseModel):
    """Схема для обновления оплаты."""
    amount: Optional[float] = Field(None, gt=0)
    payment_method: Optional[PaymentMethod] = None
    status: Optional[PaymentStatus] = None
    payment_date: Optional[datetime] = None


class PaymentResponse(PaymentBase):
    """Схема ответа с данными оплаты."""
    id: int
    created_at: datetime
    student_id: int
    
    # Дополнительная информация для отображения
    student_name: Optional[str] = None
    lesson_datetime: Optional[datetime] = None
    lesson_topic: Optional[str] = None
    teacher_name: Optional[str] = None
    
    class Config:
        from_attributes = True


# ========== Auth Schemas ==========

class Token(BaseModel):
    """Схема токена авторизации."""
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Данные из токена."""
    username: Optional[str] = None




