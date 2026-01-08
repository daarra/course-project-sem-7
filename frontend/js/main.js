// Переключение между вкладками
function showTab(tabName) {
    // Скрываем все вкладки
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });
    // Убираем активность у всех кнопок
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    // Показываем выбранную вкладку
    document.getElementById(`${tabName}-tab`).classList.add('active');
    // Делаем кнопку активной
    event.target.classList.add('active');
    // Загружаем данные для вкладки (только если авторизован)
    if (isLoggedIn()) {
        if (tabName === 'lessons') {
            loadLessons();
        } else if (tabName === 'users') {
            loadTeachers();
            loadStudents();
        } else if (tabName === 'payments') {
            loadPayments();
        }
    }
}

// Форматирование даты для input datetime-local
// Конвертирует UTC время (приходящее с сервера) в локальное время для input
function formatDateTimeLocal(dateString) {
    if (!dateString) return '';
    // new Date(dateString) интерпретирует ISO строку как UTC время
    const date = new Date(dateString);
    // Используем getFullYear(), getMonth() и т.д. - они возвращают локальное время
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    const hours = String(date.getHours()).padStart(2, '0');
    const minutes = String(date.getMinutes()).padStart(2, '0');
    return `${year}-${month}-${day}T${hours}:${minutes}`;
}

// Настройка интерфейса в зависимости от роли пользователя
async function setupRoleBasedUI() {
    const user = await getCurrentUser();
    if (!user) {
        // Скрываем все элементы, требующие авторизации
        document.getElementById('tab-btn-users').style.display = 'none';
        document.getElementById('tab-btn-payments').style.display = 'none';
        return;
    }
    
    const role = user.role;
    
    // Всегда показываем вкладку "Занятия"
    document.getElementById('tab-btn-lessons').style.display = 'block';
    
    // Ученик видит только свои занятия (только просмотр)
    if (role === 'student') {
        document.getElementById('tab-btn-users').style.display = 'none';
        document.getElementById('tab-btn-payments').style.display = 'none';
        document.getElementById('btn-add-lesson').style.display = 'none';
        document.getElementById('btn-add-payment').style.display = 'none';
        document.getElementById('filter-teacher-search').style.display = 'none';
        document.getElementById('filter-student-search').style.display = 'none';
        const btnAddUsers = document.getElementById('btn-add-users');
        if (btnAddUsers) btnAddUsers.style.display = 'none';
    }
    // Преподаватель видит только свои занятия (может создавать) и оплаты по своим занятиям
    else if (role === 'teacher') {
        document.getElementById('tab-btn-users').style.display = 'none';
        document.getElementById('tab-btn-payments').style.display = 'block';
        document.getElementById('btn-add-lesson').style.display = 'inline-flex';
        document.getElementById('btn-add-payment').style.display = 'none';
        // Преподаватель не может искать других преподавателей - он видит только свои занятия
        document.getElementById('filter-teacher-search').style.display = 'none';
        document.getElementById('filter-student-search').style.display = 'block'; // Может искать учеников
        const btnAddUsers = document.getElementById('btn-add-users');
        if (btnAddUsers) btnAddUsers.style.display = 'none';
    }
    // Админ видит всё
    else if (role === 'admin') {
        document.getElementById('tab-btn-users').style.display = 'block';
        document.getElementById('tab-btn-payments').style.display = 'block';
        document.getElementById('btn-add-lesson').style.display = 'inline-flex';
        document.getElementById('btn-add-payment').style.display = 'inline-flex';
        document.getElementById('filter-teacher-search').style.display = 'block';
        document.getElementById('filter-student-search').style.display = 'block';
        const btnAddUsers = document.getElementById('btn-add-users');
        if (btnAddUsers) btnAddUsers.style.display = 'flex';
    }
}

// Инициализация при загрузке страницы
document.addEventListener('DOMContentLoaded', async function() {
    // Гарантируем, что формы создания и редактирования занятия скрыты по умолчанию
    const createLessonFormContainer = document.getElementById('create-lesson-form');
    if (createLessonFormContainer) {
        createLessonFormContainer.classList.remove('show');
        // Принудительно скрываем через inline стиль с !important
        createLessonFormContainer.style.cssText = 'display: none !important;';
    }
    const editLessonFormContainer = document.getElementById('edit-lesson-form');
    if (editLessonFormContainer) {
        editLessonFormContainer.style.display = 'none';
    }
    
    if (isLoggedIn()) {
        await setupRoleBasedUI();
        loadLessons();
    }
    
    // Привязываем обработчик формы создания занятия один раз при загрузке
    setTimeout(() => {
        const createLessonForm = document.querySelector('#create-lesson-form-element');
        if (createLessonForm && typeof createLesson === 'function') {
            createLessonForm.addEventListener('submit', createLesson);
            console.log('createLesson form handler attached (once on page load)');
        }
    }, 200);
});

