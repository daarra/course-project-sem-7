# English Online Scheduler

Система управления расписанием занятий онлайн-школы английского языка с интеграцией Zoom и автоматическими email-уведомлениями.

Система предназначена для управления расписанием индивидуальных занятий между преподавателями и учениками. Включает автоматическое создание Zoom-конференций и отправку напоминаний о предстоящих занятиях.

## Архитектура

Проект использует **многоуровневую архитектуру (Layered Architecture)**:

```
┌─────────────────────────────────────────┐
│  Presentation Layer (FastAPI Routers)   │
├─────────────────────────────────────────┤
│  Business Logic Layer (Services)        │
├─────────────────────────────────────────┤
│  Integration Layer (Adapters)           │
│    - Zoom Adapter (REST API)            │
│    - Notification Adapter (SMTP)        │
├─────────────────────────────────────────┤
│  Data Access Layer (SQLAlchemy)         │
└─────────────────────────────────────────┘
```

### Интеграции

- **Zoom API** (OAuth 2.0 Server-to-Server)
  - Автоматическое создание видеоконференций
  - Обновление конференций при изменении времени занятия
  - Использование паттерна Adapter для изоляции зависимостей

- **Mail.ru SMTP** (Email уведомления)
  - Автоматические напоминания за 24 часа и 1 час до занятия
  - Персонализированные шаблоны писем
  - Фоновый планировщик (APScheduler)

## Структура проекта

```
.
├── adapters/              # Адаптеры для внешних сервисов
│   ├── zoom_adapter.py
│   └── notification_adapter.py
├── frontend/              # Клиентская часть
│   ├── css/
│   ├── js/
│   └── index.html
├── models/                # SQLAlchemy модели
│   └── models.py
├── routers/               # FastAPI роутеры
│   ├── auth.py
│   ├── lessons.py
│   ├── payments.py
│   └── users.py
├── schemas/               # Pydantic схемы
│   └── schemas.py
├── services/              # Бизнес-логика
│   └── lesson_service.py
├── tasks/                 # Фоновые задачи
│   └── reminder_scheduler.py
├── config.py
├── database.py
├── main.py
├── seed_data.py
└── requirements.txt
```
### Установка и запуск

#### 1. Клонирование репозитория

```bash
cd "course project"
```

#### 2. Создание виртуального окружения

```bash
# Linux/Mac
python3 -m venv venv
source venv/bin/activate

# Windows
python -m venv venv
venv\Scripts\activate
```

#### 3. Установка зависимостей

```bash
pip install -r requirements.txt
```

#### 4. Настройка переменных окружения

Создайте файл `.env` в корне проекта:

```env
# База данных (по умолчанию используется SQLite)
DATABASE_URL=sqlite:///./scheduler.db

# JWT секретный ключ
SECRET_KEY=your-secret-key-change-in-production

# Zoom API (опционально - если не настроено, работает в mock режиме)
ZOOM_USE_MOCK=True
# ZOOM_ACCOUNT_ID=your_account_id
# ZOOM_CLIENT_ID=your_client_id
# ZOOM_CLIENT_SECRET=your_client_secret

# SMTP Mail.ru для отправки email (рекомендуется)
SMTP_ENABLED=True
SMTP_HOST=smtp.mail.ru
SMTP_PORT=465
SMTP_USE_SSL=True
SMTP_USERNAME=your-email@mail.ru
SMTP_PASSWORD=your-app-password-from-mailru
SMTP_FROM_EMAIL=your-email@mail.ru
SMTP_FROM_NAME=English School
```

**Важно для Mail.ru**: Используйте пароль для внешних приложений (не обычный пароль от почты). Создается в настройках безопасности Mail.ru.

#### 5. Инициализация базы данных

База данных создастся автоматически при первом запуске, или заполните её тестовыми данными:

```bash
python seed_data.py
```

Это создаст:
- Преподавателей
- Учеников
- Тестовые занятия
- Тестовые оплаты

**Тестовые учетные данные:**
- Администратор: `admin@demo.com` / `admin123`
- Преподаватель: `teacher@demo.com` / `teacher123`
- Ученик: `student@demo.com` / `student123`

#### 6. Запуск приложения

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

#### 7. Открытие в браузере

- **Frontend**: Откройте файл `frontend/index.html` в браузере
- **API Documentation**: http://localhost:8000/docs
- **API Base URL**: http://localhost:8000

## Настройка интеграций

### Zoom API (опционально)

Для использования реального Zoom API (вместо mock режима):

1. Создайте приложение в [Zoom Marketplace](https://marketplace.zoom.us/)
2. Выберите тип: **Server-to-Server OAuth**
3. Добавьте scopes: `meeting:write:meeting`, `meeting:write:admin`
4. Скопируйте: Account ID, Client ID, Client Secret
5. Добавьте в `.env`:
   ```env
   ZOOM_USE_MOCK=False
   ZOOM_ACCOUNT_ID=your_account_id
   ZOOM_CLIENT_ID=your_client_id
   ZOOM_CLIENT_SECRET=your_client_secret
   ```

Подробная инструкция в документации Zoom OAuth.

### Mail.ru SMTP 

1. Войдите в [Mail.ru](https://mail.ru/)
2. Настройки → Пароли и приложения → Пароли для внешних приложений
3. Создайте новый пароль для приложения
4. Добавьте в `.env` (см. шаг 4 выше)

#### 8. Docker
Для запуска через Docker:

```bash
docker-compose up --build
```
