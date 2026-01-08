"""
English Online Scheduler - MVP
Система управления расписанием занятий онлайн-школы английского языка.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from config import settings
from database import init_db
from models import Base
from routers import health, lessons, users, payments, auth, test_reminders
from routers import webhooks
from tasks.reminder_scheduler import get_reminder_scheduler

# Инициализация БД при старте
try:
    engine, _ = init_db()
    # Создание таблиц при старте (для разработки)
    Base.metadata.create_all(bind=engine)
except Exception as e:
    print(f"⚠️  Предупреждение: Не удалось подключиться к БД: {e}")
    print("   Для работы приложения требуется настроить DATABASE_URL в .env")

app = FastAPI(
    title=settings.APP_NAME,
    description="MVP системы управления расписанием занятий онлайн-школы английского языка с интеграцией Zoom и уведомлений",
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Настройка CORS для работы с фронтендом
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://localhost:8080",
        "http://127.0.0.1:8000",
        "http://127.0.0.1:8080",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://0.0.0.0:8080",
        "http://0.0.0.0:8000",
    ],  # Разрешённые origins для фронтенда
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключение статических файлов фронтенда (если нужно)
# app.mount("/static", StaticFiles(directory="frontend"), name="static")

# Подключение роутеров
app.include_router(health.router)
app.include_router(test_reminders.router)
app.include_router(lessons.router)
app.include_router(users.router)
app.include_router(payments.router)
app.include_router(auth.router)

# Webhooks для внешних сервисов
try:
    from routers import webhooks
    app.include_router(webhooks.router, prefix="/api")
except ImportError:
    pass  # Webhooks роутер опционален


@app.get("/")
async def root():
    """Корневой эндпоинт для проверки работоспособности сервера."""
    return {
        "status": "ok",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION
    }


@app.get("/health")
async def health_check():
    """Health check эндпоинт."""
    return {"status": "healthy"}


@app.on_event("startup")
async def startup_event():
    """Событие запуска приложения."""
    # Запускаем планировщик напоминаний
    try:
        reminder_scheduler = get_reminder_scheduler()
        reminder_scheduler.start()
        print("✅ Reminder scheduler started")
    except Exception as e:
        print(f"⚠️  Warning: Failed to start reminder scheduler: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Событие остановки приложения."""
    # Останавливаем планировщик напоминаний
    try:
        reminder_scheduler = get_reminder_scheduler()
        reminder_scheduler.stop()
        print("✅ Reminder scheduler stopped")
    except Exception as e:
        print(f"⚠️  Warning: Failed to stop reminder scheduler: {e}")
