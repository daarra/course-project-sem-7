"""
Роутер для управления пользователями (преподаватели и ученики).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from database import get_db
from schemas.schemas import TeacherResponse, StudentResponse, TeacherCreate, StudentCreate
from models.models import Teacher, Student

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("/teachers", response_model=List[TeacherResponse])
async def get_teachers(
    skip: int = 0,
    limit: int = 100,
    search: Optional[str] = Query(None, description="Поиск по имени или email"),
    db: Session = Depends(get_db)
):
    """Получение списка всех преподавателей с возможностью поиска."""
    query = db.query(Teacher)
    
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (Teacher.full_name.ilike(search_term)) |
            (Teacher.email.ilike(search_term))
        )
    
    teachers = query.offset(skip).limit(limit).all()
    return teachers


@router.get("/students", response_model=List[StudentResponse])
async def get_students(
    skip: int = 0,
    limit: int = 100,
    search: Optional[str] = Query(None, description="Поиск по имени или email"),
    db: Session = Depends(get_db)
):
    """Получение списка всех учеников с возможностью поиска."""
    query = db.query(Student)
    
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (Student.full_name.ilike(search_term)) |
            (Student.email.ilike(search_term))
        )
    
    students = query.offset(skip).limit(limit).all()
    return students


@router.post("/teachers", response_model=TeacherResponse, status_code=201)
async def create_teacher(
    teacher_data: TeacherCreate,
    db: Session = Depends(get_db)
):
    """Создание нового преподавателя."""
    # Проверяем, нет ли уже преподавателя с таким email
    existing = db.query(Teacher).filter(Teacher.email == teacher_data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Teacher with email {teacher_data.email} already exists")
    
    new_teacher = Teacher(**teacher_data.model_dump())
    db.add(new_teacher)
    
    try:
        db.commit()
        db.refresh(new_teacher)
        return new_teacher
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create teacher: {str(e)}")


@router.post("/students", response_model=StudentResponse, status_code=201)
async def create_student(
    student_data: StudentCreate,
    db: Session = Depends(get_db)
):
    """Создание нового ученика."""
    # Проверяем, нет ли уже ученика с таким email
    existing = db.query(Student).filter(Student.email == student_data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Student with email {student_data.email} already exists")
    
    new_student = Student(**student_data.model_dump())
    db.add(new_student)
    
    try:
        db.commit()
        db.refresh(new_student)
        return new_student
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create student: {str(e)}")


@router.get("/teachers/{teacher_id}", response_model=TeacherResponse)
async def get_teacher(
    teacher_id: int,
    db: Session = Depends(get_db)
):
    """Получение преподавателя по ID."""
    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not teacher:
        raise HTTPException(status_code=404, detail=f"Teacher with id {teacher_id} not found")
    return teacher


@router.get("/students/{student_id}", response_model=StudentResponse)
async def get_student(
    student_id: int,
    db: Session = Depends(get_db)
):
    """Получение ученика по ID."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student with id {student_id} not found")
    return student

