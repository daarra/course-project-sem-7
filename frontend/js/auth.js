// AUTH LOGIC: registration, login, logout, token storage and injection

async function apiLogin(email, password) {
    const loginUrl = API_BASE_URL + '/api/auth/login';
    console.log('Попытка входа на:', loginUrl);
    
    try {
        // FastAPI expects OAuth2PasswordRequestForm (x-www-form-urlencoded)
        const params = new URLSearchParams();
        params.append('username', email);
        params.append('password', password);
        
        console.log('Отправка запроса на:', loginUrl);
        const response = await fetch(loginUrl, {
            method: 'POST',
            mode: 'cors',
            headers: { 
                'Content-Type': 'application/x-www-form-urlencoded',
                'Accept': 'application/json'
            },
            body: params.toString()
        });
        
        console.log('Получен ответ:', response.status, response.statusText);
        
        if (!response.ok) {
            let errorMessage = `Ошибка входа (код ${response.status})`;
            try {
                const errorData = await response.json();
                errorMessage = errorData.detail || errorMessage;
            } catch (e) {
                // Если не удалось распарсить JSON, используем текст ответа
                const text = await response.text().catch(() => '');
                errorMessage = text || errorMessage;
            }
            throw new Error(errorMessage);
        }
        
        const data = await response.json();
        console.log('Успешный вход, получен токен');
        return data;  // { access_token, token_type }
    } catch (error) {
        console.error('Login error details:', {
            name: error.name,
            message: error.message,
            stack: error.stack
        });
        
        // Проверяем различные типы ошибок сети
        if (error instanceof TypeError || 
            error.message.includes('fetch') || 
            error.message.includes('Failed to fetch') || 
            error.message.includes('NetworkError') ||
            error.message.includes('CORS')) {
            throw new Error('Не удалось подключиться к серверу. Проверьте, что backend запущен на ' + API_BASE_URL + ' и CORS настроен правильно.');
        }
        // Если это уже наша ошибка, просто пробрасываем её
        throw error;
    }
}

async function apiRegister(username, email, password, role) {
    const response = await fetch(API_BASE_URL + '/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            username, email, password, role
        })
    });
    if (!response.ok) {
        throw new Error((await response.json()).detail || 'Ошибка регистрации');
    }
    return await response.json();
}

function saveToken(token) {
    localStorage.setItem('access_token', token);
}

function getToken() {
    return localStorage.getItem('access_token');
}

function logout() {
    localStorage.removeItem('access_token');
    window.location.reload();
}

// UI logic for modals/forms
function showAuthModal() {
    document.getElementById('auth-modal').style.display = 'flex';
}
function hideAuthModal() {
    document.getElementById('auth-modal').style.display = 'none';
}

function isLoggedIn() {
    return !!getToken();
}

// Получение информации о текущем пользователе
let currentUser = null;

async function getCurrentUser() {
    if (!isLoggedIn()) {
        return null;
    }
    if (currentUser) {
        return currentUser;
    }
    try {
        const response = await fetch(API_BASE_URL + '/api/auth/me', {
            method: 'GET',
            headers: {
                'Authorization': `Bearer ${getToken()}`
            }
        });
        if (response.ok) {
            currentUser = await response.json();
            return currentUser;
        } else {
            if (response.status === 401 || response.status === 403) {
                logout();
            }
            return null;
        }
    } catch (error) {
        console.error('Ошибка получения информации о пользователе:', error);
        return null;
    }
}

function getUserRole() {
    return currentUser ? currentUser.role : null;
}

// Привязка событий формы входа/регистрации
function setupAuthForms() {
    const loginForm = document.getElementById('login-form');
    const regForm = document.getElementById('register-form');
    const loginError = document.getElementById('login-error');
    const regError = document.getElementById('register-error');
    const switchToReg = document.getElementById('show-register');
    const switchToLog = document.getElementById('show-login');

    loginForm.onsubmit = async function(e) {
        e.preventDefault();
        loginError.textContent = '';
        loginError.style.display = 'none';
        loginError.className = 'auth-error';
        const submitBtn = loginForm.querySelector('button[type="submit"]');
        const originalText = submitBtn.textContent;
        submitBtn.disabled = true;
        submitBtn.textContent = 'Вход...';
        
        try {
            const email = loginForm.email.value.trim();
            const password = loginForm.password.value;
            
            if (!email || !password) {
                throw new Error('Заполните все поля');
            }
            
            console.log('Попытка входа:', { email, apiUrl: API_BASE_URL + '/api/auth/login' });
            const data = await apiLogin(email, password);
            console.log('Успешный вход, токен получен');
            saveToken(data.access_token);
            hideAuthModal();
            window.location.reload();
        } catch (err) {
            console.error('Ошибка входа:', err);
            loginError.textContent = err.message || 'Произошла ошибка при входе';
            loginError.style.display = 'block';
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = originalText;
        }
    };

    regForm.onsubmit = async function(e) {
        e.preventDefault();
        regError.textContent = '';
        regError.style.display = 'none';
        regError.className = 'auth-error';
        const submitBtn = regForm.querySelector('button[type="submit"]');
        const originalText = submitBtn.textContent;
        submitBtn.disabled = true;
        submitBtn.textContent = 'Создание...';
        
        try {
            const username = regForm.username.value.trim();
            const email = regForm.email.value.trim();
            const password = regForm.password.value;
            const role = regForm.role.value;
            
            if (!username || !email || !password) {
                throw new Error('Заполните все поля');
            }
            
            await apiRegister(username, email, password, role);
            regError.className = 'auth-success';
            regError.textContent = 'Успешно! Теперь войдите.';
            regError.style.display = 'block';
        } catch (err) {
            regError.className = 'auth-error';
            regError.textContent = err.message || 'Произошла ошибка при регистрации';
            regError.style.display = 'block';
        } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = originalText;
        }
    };

    switchToReg.onclick = function(e) {
        e.preventDefault();
        loginForm.style.display = 'none';
        regForm.style.display = 'flex';
        loginError.style.display = 'none';
    };
    switchToLog.onclick = function(e) {
        e.preventDefault();
        regForm.style.display = 'none';
        loginForm.style.display = 'flex';
        regError.style.display = 'none';
    };
}

document.addEventListener('DOMContentLoaded', async function() {
    if (!isLoggedIn()) {
        showAuthModal();
    } else {
        document.getElementById('logout-btn').style.display = 'inline-block';
        // Настройка UI в зависимости от роли
        if (typeof setupRoleBasedUI === 'function') {
            await setupRoleBasedUI();
        }
    }
    setupAuthForms();
});

