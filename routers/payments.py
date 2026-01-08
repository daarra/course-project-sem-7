"""
Роутер для управления оплатами.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from database import get_db
from schemas.schemas import PaymentCreate, PaymentUpdate, PaymentResponse
from models.models import Payment, PaymentStatus, Lesson, Student, Teacher

router = APIRouter(prefix="/api/payments", tags=["Payments"])


@router.get("", response_model=List[PaymentResponse])
async def get_payments(
    lesson_id: Optional[int] = Query(None, description="Фильтр по ID занятия"),
    student_id: Optional[int] = Query(None, description="Фильтр по ID ученика"),
    status: Optional[PaymentStatus] = Query(None, description="Фильтр по статусу оплаты"),
    skip: int = Query(0, ge=0, description="Количество пропускаемых записей"),
    limit: int = Query(100, ge=1, le=1000, description="Максимальное количество записей"),
    db: Session = Depends(get_db)
):
    """
    Получение списка оплат с фильтрацией.
    
    Поддерживаемые фильтры:
    - lesson_id: фильтр по занятию
    - student_id: фильтр по ученику
    - status: фильтр по статусу оплаты
    """
    from sqlalchemy.orm import joinedload
    
    # Загружаем оплаты с связанными данными используя joinedload для избежания N+1 проблемы
    query = db.query(Payment).options(
        joinedload(Payment.student),
        joinedload(Payment.lesson).joinedload(Lesson.teacher)
    )
    
    if lesson_id:
        query = query.filter(Payment.lesson_id == lesson_id)
    if student_id:
        query = query.filter(Payment.student_id == student_id)
    if status:
        query = query.filter(Payment.status == status)
    
    payments = query.order_by(Payment.created_at.desc()).offset(skip).limit(limit).all()
    
    # Преобразуем в PaymentResponse с дополнительной информацией
    result = []
    for payment in payments:
        payment_dict = {
            "id": payment.id,
            "lesson_id": payment.lesson_id,
            "student_id": payment.student_id,
            "amount": payment.amount,
            "payment_method": payment.payment_method,
            "payment_date": payment.payment_date,
            "status": payment.status,
            "created_at": payment.created_at,
            "student_name": payment.student.full_name if payment.student else None,
            "lesson_datetime": payment.lesson.datetime if payment.lesson else None,
            "lesson_topic": payment.lesson.topic if payment.lesson else None,
            "teacher_name": payment.lesson.teacher.full_name if payment.lesson and payment.lesson.teacher else None,
        }
        result.append(PaymentResponse(**payment_dict))
    
    return result


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: int,
    db: Session = Depends(get_db)
):
    """Получение оплаты по ID с дополнительной информацией."""
    from sqlalchemy.orm import joinedload
    
    payment = db.query(Payment).options(
        joinedload(Payment.student),
        joinedload(Payment.lesson).joinedload(Lesson.teacher)
    ).filter(Payment.id == payment_id).first()
    
    if not payment:
        raise HTTPException(status_code=404, detail=f"Payment with id {payment_id} not found")
    
    # Преобразуем в PaymentResponse с дополнительной информацией
    payment_dict = {
        "id": payment.id,
        "lesson_id": payment.lesson_id,
        "student_id": payment.student_id,
        "amount": payment.amount,
        "payment_method": payment.payment_method,
        "payment_date": payment.payment_date,
        "status": payment.status,
        "created_at": payment.created_at,
        "student_name": payment.student.full_name if payment.student else None,
        "lesson_datetime": payment.lesson.datetime if payment.lesson else None,
        "lesson_topic": payment.lesson.topic if payment.lesson else None,
        "teacher_name": payment.lesson.teacher.full_name if payment.lesson and payment.lesson.teacher else None,
    }
    return PaymentResponse(**payment_dict)


@router.post("", response_model=PaymentResponse, status_code=201)
async def create_payment(
    payment_data: PaymentCreate,
    db: Session = Depends(get_db)
):
    """
    Создание новой записи об оплате.
    
    Проверяет существование занятия перед созданием оплаты.
    """
    # Проверяем существование занятия
    lesson = db.query(Lesson).filter(Lesson.id == payment_data.lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail=f"Lesson with id {payment_data.lesson_id} not found")
    
    new_payment = Payment(
        lesson_id=payment_data.lesson_id,
        amount=payment_data.amount,
        payment_date=payment_data.payment_date,
        payment_method=payment_data.payment_method,
        status=payment_data.status
    )
    
    db.add(new_payment)
    
    try:
        db.commit()
        db.refresh(new_payment)
        return new_payment
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create payment: {str(e)}")


@router.put("/{payment_id}", response_model=PaymentResponse)
async def update_payment(
    payment_id: int,
    payment_update: PaymentUpdate,
    db: Session = Depends(get_db)
):
    """Обновление записи об оплате."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail=f"Payment with id {payment_id} not found")
    
    # Обновляем поля
    update_data = payment_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(payment, field, value)
    
    try:
        db.commit()
        db.refresh(payment)
        return payment
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update payment: {str(e)}")


@router.patch("/{payment_id}/status", response_model=PaymentResponse)
async def update_payment_status(
    payment_id: int,
    status: PaymentStatus,
    db: Session = Depends(get_db)
):
    """Изменение статуса оплаты."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail=f"Payment with id {payment_id} not found")
    
    payment.status = status
    
    try:
        db.commit()
        db.refresh(payment)
        return payment
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update payment status: {str(e)}")

