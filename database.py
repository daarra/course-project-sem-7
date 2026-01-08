"""
Настройка подключения к базе данных PostgreSQL.
"""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from config import settings

# Базовый класс для моделей (создаём раньше, чтобы не зависеть от engine)
Base = declarative_base()

# Создание движка базы данных (ленивая инициализация)
engine = None
SessionLocal = None


def init_db():
    """Инициализация подключения к БД."""
    global engine, SessionLocal
    if engine is None:
        # Для SQLite нужны специальные параметры
        connect_args = {}
        if settings.DATABASE_URL.startswith("sqlite"):
            connect_args = {"check_same_thread": False}
        
        # Для SQLite не используем pool_pre_ping
        engine_kwargs = {
            "connect_args": connect_args,
            "echo": settings.DEBUG
        }
        if not settings.DATABASE_URL.startswith("sqlite"):
            engine_kwargs["pool_pre_ping"] = True
        
        engine = create_engine(
            settings.DATABASE_URL,
            **engine_kwargs
        )
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return engine, SessionLocal


def get_db():
    """
    Dependency для получения сессии базы данных.
    Используется в FastAPI роутерах.
    """
    global SessionLocal
    if SessionLocal is None:
        init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

