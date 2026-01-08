// Конфигурация API
const API_BASE_URL = 'http://localhost:8000';

// Вспомогательные функции для работы с API
async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE_URL}${endpoint}`;
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json',
        },
    };
    const config = { ...defaultOptions, ...options };
    // Вставка JWT access_token, если существует
    if (typeof getToken === 'function') {
        const token = getToken();
        if (token) {
            config.headers = config.headers || {};
            config.headers['Authorization'] = `Bearer ${token}`;
        }
    }
    if (
        config.body &&
        typeof config.body === 'object' &&
        config.headers['Content-Type'] === 'application/json'
    ) {
        config.body = JSON.stringify(config.body);
    }
    try {
        const response = await fetch(url, config);
        if (response.status === 401 || response.status === 403) {
            // Если неавторизован — сразу разлогиниться и вернуть ошибку
            if (typeof logout === 'function') logout();
            throw new Error('Не авторизован! Пожалуйста, войдите заново.');
        }
        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: 'Ошибка сервера' }));
            // Если это ошибка валидации (422), показываем детали
            if (response.status === 422 && error.detail && Array.isArray(error.detail)) {
                const validationErrors = error.detail.map(err => {
                    const field = err.loc ? err.loc.join('.') : 'unknown';
                    return `${field}: ${err.msg}`;
                }).join('; ');
                throw new Error(`Ошибка валидации: ${validationErrors}`);
            }
            throw new Error(error.detail || `HTTP error! status: ${response.status}`);
        }
        // Если ответ пустой (204 No Content)
        if (response.status === 204) {
            return null;
        }
        return await response.json();
    } catch (error) {
        console.error('API request error:', error);
        throw error;
    }
}

// GET запрос
async function apiGet(endpoint) {
    return apiRequest(endpoint, { method: 'GET' });
}
// POST запрос
async function apiPost(endpoint, data) {
    return apiRequest(endpoint, {
        method: 'POST',
        body: data,
    });
}
// PUT запрос
async function apiPut(endpoint, data) {
    return apiRequest(endpoint, {
        method: 'PUT',
        body: data,
    });
}
// PATCH запрос
async function apiPatch(endpoint, data) {
    return apiRequest(endpoint, {
        method: 'PATCH',
        body: data,
    });
}
// DELETE запрос
async function apiDelete(endpoint) {
    return apiRequest(endpoint, { method: 'DELETE' });
}
// Показать сообщение пользователю
function showMessage(text, type = 'info') {
    const messageEl = document.getElementById('message');
    messageEl.textContent = text;
    messageEl.className = `message ${type} show`;
    setTimeout(() => {
        messageEl.classList.remove('show');
    }, 3000);
}
// Форматирование даты в формат ДД.ММ.ГГГГ ЧЧ:ММ
function formatDateTime(dateString) {
    if (!dateString) return '-';
    const date = new Date(dateString);
    const day = String(date.getDate()).padStart(2, '0');
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const year = date.getFullYear();
    const hours = String(date.getHours()).padStart(2, '0');
    const minutes = String(date.getMinutes()).padStart(2, '0');
    return `${day}.${month}.${year} ${hours}:${minutes}`;
}
// Получить статус на русском
function getStatusText(status) {
    const statusMap = {
        'запланировано': 'Запланировано',
        'проведено': 'Проведено',
        'отменено': 'Отменено',
        'перенесено': 'Перенесено',
        'ожидается': 'Ожидается',
        'оплачено': 'Оплачено',
    };
    return statusMap[status] || status;
}
// Получить класс для статуса
function getStatusClass(status) {
    const classMap = {
        'запланировано': 'planned',
        'проведено': 'completed',
        'отменено': 'cancelled',
        'перенесено': 'postponed',
        'оплачено': 'completed',
        'ожидается': 'planned',
    };
    return classMap[status] || '';
}
