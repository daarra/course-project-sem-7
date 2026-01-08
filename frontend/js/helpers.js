// Вспомогательные функции для загрузки списков в select

// Кэш для списков преподавателей и учеников
let teachersCache = null;
let studentsCache = null;

// Загрузка списка преподавателей для autocomplete
async function loadTeachersForSelect() {
    const datalist = document.getElementById('teachers-list');
    if (!datalist) {
        console.warn('loadTeachersForSelect: datalist не найден');
        return;
    }
    
    // Если данные уже загружены в кэше
    if (teachersCache && teachersCache.length > 0) {
        updateTeachersDatalist(datalist, teachersCache);
        return;
    }
    
    try {
        console.log('loadTeachersForSelect: загрузка преподавателей...');
        const teachers = await apiGet('/api/users/teachers');
        console.log('loadTeachersForSelect: получено преподавателей', teachers.length);
        console.log('loadTeachersForSelect: список преподавателей', teachers);
        
        if (!teachers || teachers.length === 0) {
            console.warn('loadTeachersForSelect: список преподавателей пуст!');
            return;
        }
        
        // Сохраняем в кэш
        teachersCache = teachers;
        
        // Обновляем datalist
        updateTeachersDatalist(datalist, teachers);
        console.log('loadTeachersForSelect: список обновлен, datalist содержит', datalist.querySelectorAll('option').length, 'опций');
    } catch (error) {
        console.error('Ошибка загрузки преподавателей:', error);
    }
}

// Обновление datalist для преподавателей
function updateTeachersDatalist(datalist, teachers) {
    datalist.innerHTML = '';
    if (!teachers || teachers.length === 0) {
        console.warn('updateTeachersDatalist: список преподавателей пуст');
        return;
    }
    teachers.forEach(teacher => {
        const option = document.createElement('option');
        // Используем только имя для простоты
        option.value = teacher.full_name;
        option.setAttribute('data-id', teacher.id);
        option.setAttribute('data-name', teacher.full_name);
        option.setAttribute('data-email', teacher.email || '');
        datalist.appendChild(option);
    });
    console.log(`updateTeachersDatalist: добавлено ${teachers.length} опций в datalist`);
}

// Загрузка списка учеников для autocomplete
async function loadStudentsForSelect() {
    // Просто загружаем данные в кэш, если их еще нет
    if (studentsCache && studentsCache.length > 0) {
        console.log('loadStudentsForSelect: данные уже загружены в кэше');
        return;
    }
    
    try {
        console.log('loadStudentsForSelect: загрузка учеников...');
        const students = await apiGet('/api/users/students');
        console.log('loadStudentsForSelect: получено учеников', students.length);
        console.log('loadStudentsForSelect: список учеников', students);
        
        if (!students || students.length === 0) {
            console.warn('loadStudentsForSelect: список учеников пуст!');
            return;
        }
        
        // Сохраняем в кэш
        studentsCache = students;
        console.log('loadStudentsForSelect: данные загружены в кэш');
    } catch (error) {
        console.error('Ошибка загрузки учеников:', error);
    }
}

// Функции для работы со статусами
function getStatusClass(status) {
    const statusMap = {
        // Статусы занятий
        'запланировано': 'planned',
        'проведено': 'completed',
        'отменено': 'cancelled',
        'перенесено': 'postponed',
        // Статусы оплат
        'ожидается': 'planned',
        'оплачено': 'completed',
        'отменено': 'cancelled'
    };
    return statusMap[status] || 'planned';
}

function getStatusText(status) {
    // Для оплат статусы уже на русском, для занятий тоже
    return status || '—';
}

// Форматирование даты для отображения
// Конвертирует UTC время (из БД) в локальное время для отображения
function formatDateTime(dateString) {
    if (!dateString) return '';
    
    // Важно: если строка приходит без указания timezone (например, "2025-12-24T08:12:00"),
    // JavaScript интерпретирует её как локальное время, а не UTC!
    // Нужно явно указывать, что это UTC время
    let dateStr = dateString;
    if (dateStr && !dateStr.endsWith('Z') && !dateStr.includes('+') && !dateStr.includes('-', 10)) {
        // Если нет timezone, добавляем Z (UTC) или +00:00
        // Но сначала проверяем, может это уже локальное время без timezone
        // В этом случае FastAPI обычно возвращает с timezone
        // Если нет, добавляем Z чтобы интерпретировать как UTC
        if (!dateStr.includes('T')) {
            dateStr = dateStr + 'T00:00:00Z';
        } else if (!dateStr.match(/[+-]\d{2}:\d{2}$/) && !dateStr.endsWith('Z')) {
            dateStr = dateStr + 'Z';  // Добавляем Z для UTC
        }
    }
    
    const date = new Date(dateStr);
    
    const options = { 
        year: 'numeric', 
        month: 'long', 
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    };
    // toLocaleDateString автоматически конвертирует UTC в локальное время
    return date.toLocaleDateString('ru-RU', options);
}


