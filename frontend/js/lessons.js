// Загрузка списка занятий
async function loadLessons() {
    const listEl = document.getElementById('lessons-list');
    listEl.innerHTML = '<p>Загрузка...</p>';

    try {
        console.log('loadLessons: начало загрузки');
        // Получаем текущего пользователя и его роль
        let currentUser = null;
        let userRole = null;
        if (typeof getCurrentUser === 'function') {
            console.log('loadLessons: получение текущего пользователя');
            currentUser = await getCurrentUser();
            userRole = currentUser ? currentUser.role : null;
            console.log('loadLessons: пользователь получен', { userRole, related_teacher_id: currentUser?.related_teacher_id, related_student_id: currentUser?.related_student_id });
        } else {
            console.warn('loadLessons: функция getCurrentUser не найдена');
        }

        // Бэкенд автоматически фильтрует занятия по роли пользователя
        // Преподаватель видит только свои занятия, ученик - только свои, админ - все
        let endpoint = '/api/lessons?';
        const params = [];
        
        // Получаем поисковые запросы и находим ID по именам (только для админов)
        if (userRole === 'admin') {
            const teacherSearch = document.getElementById('filter-teacher-search')?.value;
            const studentSearch = document.getElementById('filter-student-search')?.value;
            
            if (teacherSearch) {
                const teachers = await apiGet(`/api/users/teachers?search=${encodeURIComponent(teacherSearch)}`);
                if (teachers.length > 0) {
                    params.push(`teacher_id=${teachers[0].id}`);
                } else {
                    listEl.innerHTML = `
                        <div class="empty-state">
                            <div class="empty-state-text">Преподаватель не найден</div>
                        </div>
                    `;
                    return;
                }
            }
            
            if (studentSearch) {
                const students = await apiGet(`/api/users/students?search=${encodeURIComponent(studentSearch)}`);
                if (students.length > 0) {
                    params.push(`student_id=${students[0].id}`);
                } else {
                    listEl.innerHTML = `
                        <div class="empty-state">
                            <div class="empty-state-text">Ученик не найден</div>
                        </div>
                    `;
                    return;
                }
            }
        }
        
        const status = document.getElementById('filter-status')?.value;
        if (status) params.push(`status=${status}`);
        endpoint += params.join('&');

        console.log('loadLessons: запрос к API', endpoint);
        const lessons = await apiGet(endpoint);
        console.log('loadLessons: получено занятий', lessons?.length || 0);

        if (lessons.length === 0) {
            listEl.innerHTML = `
                <div class="empty-state">
                    <div class="empty-state-icon">📅</div>
                    <div class="empty-state-text">Занятий не найдено</div>
                    <div class="empty-state-hint">Попробуйте изменить фильтры</div>
                </div>
            `;
            return;
        }

        // userRole уже получен выше, используем его
        const canEdit = userRole === 'admin' || userRole === 'teacher';
        
        let html = '<div class="lessons-grid">';
        
        lessons.forEach(lesson => {
            const statusBadge = canEdit 
                ? `<select class="status-select" data-lesson-id="${lesson.id}" onchange="updateLessonStatus(${lesson.id}, this.value)">
                    <option value="запланировано" ${lesson.status === 'запланировано' ? 'selected' : ''}>Запланировано</option>
                    <option value="проведено" ${lesson.status === 'проведено' ? 'selected' : ''}>Проведено</option>
                    <option value="отменено" ${lesson.status === 'отменено' ? 'selected' : ''}>Отменено</option>
                    <option value="перенесено" ${lesson.status === 'перенесено' ? 'selected' : ''}>Перенесено</option>
                   </select>`
                : `<span class="status-badge ${getStatusClass(lesson.status)}">${getStatusText(lesson.status)}</span>`;
            
            const actionsHtml = canEdit 
                ? `<div class="lesson-card-actions">
                    <button class="btn btn-primary" onclick="showEditLessonForm(${lesson.id})">✏️ Редактировать</button>
                    ${lesson.status !== 'отменено' ? `<button class="btn btn-danger" onclick="cancelLesson(${lesson.id})">❌ Отменить</button>` : ''}
                    ${!lesson.zoom_link ? `<button class="btn btn-success" onclick="retryZoom(${lesson.id})">🎥 Создать Zoom</button>` : ''}
                   </div>`
                : '';
            
            // Zoom ссылка отображается только если:
            // 1. Ссылка существует
            // 2. До начала занятия осталось не более 1 часа (или занятие уже началось)
            const now = new Date();
            // Конвертируем время из UTC (как оно хранится в БД) в локальное время
            let lessonDateStr = lesson.datetime;
            if (lessonDateStr && !lessonDateStr.endsWith('Z') && !lessonDateStr.includes('+') && !lessonDateStr.includes('-', 10)) {
                lessonDateStr = lessonDateStr + 'Z';
            }
            const lessonDate = new Date(lessonDateStr);
            const timeUntilLesson = lessonDate.getTime() - now.getTime();
            const oneHourInMs = 60 * 60 * 1000; // 1 час в миллисекундах
            
            // Показываем ссылку за 1 час до начала занятия и позже
            const showZoomLink = lesson.zoom_link && timeUntilLesson <= oneHourInMs && timeUntilLesson > 0;
            
            // Форматируем время до занятия для сообщения
            let timeUntilText = '';
            if (timeUntilLesson > 0) {
                const hoursUntil = Math.floor(timeUntilLesson / (60 * 60 * 1000));
                const minutesUntil = Math.floor((timeUntilLesson % (60 * 60 * 1000)) / (60 * 1000));
                if (hoursUntil > 0) {
                    timeUntilText = `через ${hoursUntil} ч.${minutesUntil > 0 ? ' ' + minutesUntil + ' мин.' : ''}`;
                } else if (minutesUntil > 0) {
                    timeUntilText = `через ${minutesUntil} мин.`;
                } else {
                    timeUntilText = 'скоро';
                }
            }
            
            const zoomLink = showZoomLink
                ? `<div class="lesson-card-zoom">
                    <a href="${lesson.zoom_link}" target="_blank" rel="noopener noreferrer" class="zoom-link">🎥 Присоединиться к Zoom</a>
                   </div>`
                : lesson.zoom_link && timeUntilLesson > 0
                    ? `<div class="lesson-card-zoom">
                        <div class="zoom-link-disabled">⏳ Ссылка будет доступна за 1 час до начала занятия${timeUntilText ? ' (' + timeUntilText + ')' : ''}</div>
                       </div>`
                    : '';
            
            html += `
                <div class="lesson-card">
                    <div class="lesson-card-header">
                        <div>
                            <div class="lesson-card-title">${lesson.topic || 'Урок #' + lesson.id}</div>
                            <div class="lesson-card-date">${formatDateTime(lesson.datetime)}</div>
                        </div>
                        ${statusBadge}
                    </div>
                    <div class="lesson-card-body">
                        <div class="lesson-card-info">
                            <div class="lesson-card-info-item">
                                <strong>👨‍🏫 Преподаватель:</strong>
                                <span>${lesson.teacher_name || `ID: ${lesson.teacher_id}`}</span>
                            </div>
                            ${userRole !== 'student' ? `
                            <div class="lesson-card-info-item">
                                <strong>👤 Ученик:</strong>
                                <span>${lesson.student_name || `ID: ${lesson.student_id}`}</span>
                            </div>
                            ` : ''}
                            <div class="lesson-card-info-item">
                                <strong>⏱ Длительность:</strong>
                                <span>${lesson.duration_minutes} минут</span>
                            </div>
                        </div>
                        ${zoomLink}
                    </div>
                    ${actionsHtml ? `<div class="lesson-card-footer">${actionsHtml}</div>` : ''}
                </div>
            `;
        });

        html += '</div>';
        listEl.innerHTML = html;

    } catch (error) {
        console.error('Ошибка загрузки занятий:', error);
        const errorMessage = error.message || 'Неизвестная ошибка';
        listEl.innerHTML = `
            <div class="empty-state">
                <div class="empty-state-icon">⚠️</div>
                <div class="empty-state-text">Ошибка загрузки занятий</div>
                <div class="empty-state-hint">${errorMessage}</div>
            </div>
        `;
        showMessage(`Ошибка загрузки занятий: ${errorMessage}`, 'error');
    }
}

// Показать форму создания занятия
async function showCreateLessonForm() {
    const formEl = document.getElementById('create-lesson-form');
    const form = formEl.querySelector('form');
    formEl.classList.add('show');
    formEl.style.cssText = 'display: block !important;';
    document.getElementById('edit-lesson-form').style.display = 'none';
    
    // Загружаем только учеников (преподаватель определяется из текущего пользователя)
    console.log('showCreateLessonForm: загрузка данных для формы');
    try {
        await loadStudentsForSelect();
        console.log('showCreateLessonForm: данные загружены');
    } catch (error) {
        console.error('showCreateLessonForm: ошибка загрузки данных', error);
        showMessage('Ошибка загрузки списка учеников', 'error');
    }
    
    // Настраиваем обработчики для autocomplete полей
    setupAutocompleteHandlers();
    
    // Обработчик формы должен быть привязан один раз при загрузке страницы
    // Не добавляем его здесь, чтобы избежать дублирования
}

// Настройка обработчиков для autocomplete полей (только для ученика)
function setupAutocompleteHandlers() {
    // Обработчик autocomplete для ученика
    setupStudentAutocomplete();
}

// Настройка autocomplete для поля ученика
function setupStudentAutocomplete() {
    const studentInput = document.getElementById('lesson-student-search');
    const studentIdInput = document.getElementById('lesson-student-id');
    const dropdown = document.getElementById('lesson-student-autocomplete');
    
    if (!studentInput || !studentIdInput || !dropdown) {
        console.warn('setupStudentAutocomplete: элементы не найдены');
        return;
    }
    
    let selectedIndex = -1;
    
    // Функция фильтрации и отображения подсказок
    function showSuggestions(query) {
        if (!studentsCache || studentsCache.length === 0) {
            dropdown.style.display = 'none';
            return;
        }
        
        const queryLower = query.toLowerCase().trim();
        if (queryLower.length === 0) {
            dropdown.style.display = 'none';
            return;
        }
        
        // Фильтруем учеников по имени (содержит введенный текст)
        const filtered = studentsCache.filter(student => 
            student.full_name.toLowerCase().includes(queryLower)
        );
        
        if (filtered.length === 0) {
            dropdown.innerHTML = '<div class="autocomplete-item">Ничего не найдено</div>';
            dropdown.style.display = 'block';
            return;
        }
        
        // Ограничиваем количество подсказок (максимум 10)
        const suggestions = filtered.slice(0, 10);
        
        dropdown.innerHTML = '';
        suggestions.forEach((student, index) => {
            const item = document.createElement('div');
            item.className = 'autocomplete-item';
            item.textContent = student.full_name;
            item.setAttribute('data-id', student.id);
            item.setAttribute('data-name', student.full_name);
            
            // Выделение совпадающего текста
            const name = student.full_name;
            const indexOfMatch = name.toLowerCase().indexOf(queryLower);
            if (indexOfMatch !== -1) {
                const before = name.substring(0, indexOfMatch);
                const match = name.substring(indexOfMatch, indexOfMatch + query.length);
                const after = name.substring(indexOfMatch + query.length);
                item.innerHTML = `${before}<strong>${match}</strong>${after}`;
            }
            
            item.addEventListener('click', function() {
                studentInput.value = student.full_name;
                studentIdInput.value = student.id;
                dropdown.style.display = 'none';
                console.log('Ученик выбран:', student.full_name, 'ID:', student.id);
            });
            
            item.addEventListener('mouseenter', function() {
                // Убираем выделение с других элементов
                dropdown.querySelectorAll('.autocomplete-item').forEach(el => {
                    el.classList.remove('active');
                });
                item.classList.add('active');
                selectedIndex = index;
            });
            
            dropdown.appendChild(item);
        });
        
        dropdown.style.display = 'block';
        selectedIndex = -1;
    }
    
    // Обработчик ввода текста
    studentInput.addEventListener('input', function(e) {
        const value = e.target.value;
        studentIdInput.value = ''; // Очищаем ID при изменении текста
        showSuggestions(value);
    });
    
    // Обработчик фокуса
    studentInput.addEventListener('focus', function() {
        if (studentInput.value.trim().length > 0) {
            showSuggestions(studentInput.value);
        }
    });
    
    // Обработчик навигации клавиатурой
    studentInput.addEventListener('keydown', function(e) {
        const items = dropdown.querySelectorAll('.autocomplete-item[data-id]');
        
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            selectedIndex = Math.min(selectedIndex + 1, items.length - 1);
            items[selectedIndex]?.scrollIntoView({ block: 'nearest' });
            items.forEach((el, i) => {
                el.classList.toggle('active', i === selectedIndex);
            });
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            selectedIndex = Math.max(selectedIndex - 1, -1);
            items.forEach((el, i) => {
                el.classList.toggle('active', i === selectedIndex);
            });
        } else if (e.key === 'Enter' && selectedIndex >= 0 && items[selectedIndex]) {
            e.preventDefault();
            items[selectedIndex].click();
        } else if (e.key === 'Escape') {
            dropdown.style.display = 'none';
            selectedIndex = -1;
        }
    });
    
    // Скрываем dropdown при клике вне его
    document.addEventListener('click', function(e) {
        if (!studentInput.contains(e.target) && !dropdown.contains(e.target)) {
            dropdown.style.display = 'none';
        }
    });
}

// Скрыть форму создания занятия
function hideCreateLessonForm() {
    const formEl = document.getElementById('create-lesson-form');
    formEl.classList.remove('show');
    formEl.style.cssText = 'display: none !important;';
    const form = formEl.querySelector('form');
    form.reset();
    
    // Очищаем input поля
    const studentIdInput = document.getElementById('lesson-student-id');
    const studentSearch = document.getElementById('lesson-student-search');
    const studentDropdown = document.getElementById('lesson-student-autocomplete');
    
    if (studentIdInput) studentIdInput.value = '';
    if (studentSearch) studentSearch.value = '';
    if (studentDropdown) studentDropdown.style.display = 'none';
}

// Показать форму редактирования занятия
async function showEditLessonForm(lessonId) {
    try {
        const lesson = await apiGet(`/api/lessons/${lessonId}`);
        
        document.getElementById('edit-lesson-id').value = lesson.id;
        document.getElementById('edit-lesson-datetime').value = formatDateTimeLocal(lesson.datetime);
        document.getElementById('edit-lesson-duration').value = lesson.duration_minutes;
        document.getElementById('edit-lesson-topic').value = lesson.topic || '';
        document.getElementById('edit-lesson-status').value = lesson.status;
        
        document.getElementById('edit-lesson-form').style.display = 'block';
        document.getElementById('create-lesson-form').style.display = 'none';
    } catch (error) {
        showMessage(`Ошибка загрузки занятия: ${error.message}`, 'error');
    }
}

// Скрыть форму редактирования занятия
function hideEditLessonForm() {
    document.getElementById('edit-lesson-form').style.display = 'none';
    document.getElementById('edit-lesson-form').querySelector('form').reset();
}

// Создать занятие
async function createLesson(event) {
    console.log('createLesson: функция вызвана', event);
    if (event) {
        event.preventDefault();
        event.stopPropagation();
        event.stopImmediatePropagation(); // Предотвращаем вызов других обработчиков
    }
    
    // Блокируем кнопку и показываем индикатор загрузки
    const form = event.target;
    const submitButton = form.querySelector('button[type="submit"]');
    if (!submitButton) {
        console.error('createLesson: кнопка submit не найдена');
        return;
    }
    
    // Проверяем, не идет ли уже создание (защита от двойной отправки)
    if (submitButton.disabled) {
        console.log('createLesson: создание уже выполняется, игнорируем повторный вызов');
        return;
    }
    
    const originalButtonText = submitButton.textContent;
    submitButton.disabled = true;
    submitButton.textContent = '⏳ Создание...';

    try {
        console.log('createLesson: начало создания занятия');
        
        const datetimeEl = document.getElementById('lesson-datetime');
        const durationEl = document.getElementById('lesson-duration');
        const topicEl = document.getElementById('lesson-topic');
        
        // Получаем ID преподавателя из текущего пользователя
        let teacher_id;
        if (typeof getCurrentUser === 'function') {
            const currentUser = await getCurrentUser();
            if (currentUser && currentUser.related_teacher_id) {
                teacher_id = currentUser.related_teacher_id;
            } else {
                throw new Error('Преподаватель не определен. Пожалуйста, войдите в систему как преподаватель.');
            }
        } else {
            throw new Error('Не удалось получить информацию о текущем пользователе');
        }
        
        // Получаем ID ученика из скрытого поля
        const studentIdInput = document.getElementById('lesson-student-id');
        const studentSearch = document.getElementById('lesson-student-search');
        
        let student_id;
        if (studentIdInput && studentIdInput.value) {
            student_id = parseInt(studentIdInput.value);
        } else if (studentSearch && studentSearch.value && studentsCache) {
            // Пытаемся найти по имени если ID не установлен
            const student = studentsCache.find(s => s.full_name === studentSearch.value);
            if (student) {
                student_id = student.id;
            }
        }
        
        if (!student_id || isNaN(student_id)) {
            throw new Error('Выберите ученика из списка подсказок');
        }
        const datetimeValue = datetimeEl.value;
        const duration_minutes = parseInt(durationEl.value);
        const topic = topicEl.value || null;
        
        console.log('createLesson: значения формы', {
            teacher_id,
            student_id,
            datetimeValue,
            duration_minutes,
            topic
        });
        
        if (!datetimeValue) {
            throw new Error('Дата и время обязательны для заполнения');
        }
        
        // datetime-local возвращает строку вида "2025-12-24T11:12" (локальное время без timezone)
        // new Date() интерпретирует это как локальное время браузера
        // toISOString() конвертирует в UTC, что правильно для хранения в БД
        
        // Важно: datetime-local возвращает локальное время, new Date() сохраняет это как локальное,
        // а toISOString() правильно конвертирует в UTC для сервера
        const dateObj = new Date(datetimeValue);
        if (isNaN(dateObj.getTime())) {
            throw new Error('Некорректная дата и время');
        }
        
        // Проверяем, что время не было неправильно сконвертировано
        // Если пользователь ввел 11:12, dateObj должен показывать 11:12 в локальном времени
        console.log('Введенное время (локальное):', datetimeValue);
        console.log('Date объект (локальное):', dateObj.toString());
        console.log('Date объект (UTC):', dateObj.toISOString());
        console.log('Локальные часы:', dateObj.getHours(), ':', dateObj.getMinutes());
        console.log('UTC часы:', dateObj.getUTCHours(), ':', dateObj.getUTCMinutes());
        
        // toISOString() конвертирует локальное время в UTC для отправки на сервер
        // Сервер будет хранить в UTC, а при отображении обратно конвертирует в локальное
        const data = {
            teacher_id: teacher_id,
            student_id: student_id,
            datetime: dateObj.toISOString(),
            duration_minutes: duration_minutes,
            topic: topic,
        };
        
        console.log('createLesson: отправка данных', data);
        
        console.log('createLesson: отправка POST запроса на /api/lessons');
        const result = await apiPost('/api/lessons', data);
        console.log('createLesson: занятие создано успешно', result);
        
        showMessage('Занятие успешно создано!', 'success');
        hideCreateLessonForm();
        loadLessons();

    } catch (error) {
        console.error('createLesson: ошибка создания занятия', error);
        const errorMessage = error.message || 'Неизвестная ошибка';
        showMessage(`Ошибка создания занятия: ${errorMessage}`, 'error');
    } finally {
        // Разблокируем кнопку
        submitButton.disabled = false;
        submitButton.textContent = originalButtonText;
    }
}

// Обновить занятие
async function updateLesson(event) {
    event.preventDefault();

    try {
        const lessonId = parseInt(document.getElementById('edit-lesson-id').value);
        
        // Получаем значения из формы
        const datetimeValue = document.getElementById('edit-lesson-datetime').value;
        const durationValue = document.getElementById('edit-lesson-duration').value;
        const topicValue = document.getElementById('edit-lesson-topic').value;
        const statusValue = document.getElementById('edit-lesson-status').value;
        
        // Валидация и форматирование данных
        if (!datetimeValue || datetimeValue.trim() === '') {
            throw new Error('Дата и время обязательны для заполнения');
        }
        
        // Преобразуем datetime-local формат в ISO строку
        // datetime-local возвращает формат "YYYY-MM-DDTHH:mm" (без секунд и timezone)
        // Создаем Date объект из этого значения
        // Важно: datetime-local возвращает локальное время, поэтому нужно корректно обработать
        const dateObj = new Date(datetimeValue);
        
        if (isNaN(dateObj.getTime())) {
            console.error('Некорректная дата:', datetimeValue);
            throw new Error('Некорректная дата и время');
        }
        
        if (!durationValue || isNaN(parseInt(durationValue)) || parseInt(durationValue) <= 0) {
            throw new Error('Некорректная длительность занятия');
        }
        
        if (!statusValue) {
            throw new Error('Статус обязателен для заполнения');
        }
        
        // Формируем объект данных для обновления
        // Важно: datetime должен быть в формате ISO 8601 с timezone
        // Отправляем все поля, которые заполнены в форме
        const data = {};
        
        // Всегда отправляем datetime (он обязателен в форме редактирования)
        // toISOString() возвращает UTC время в формате ISO 8601
        try {
            const isoString = dateObj.toISOString();
            if (!isoString || isoString === 'Invalid Date' || isoString.length === 0) {
                throw new Error('Ошибка преобразования даты в ISO формат');
            }
            data.datetime = isoString;
        } catch (error) {
            console.error('Ошибка преобразования даты:', error, 'dateObj:', dateObj, 'datetimeValue:', datetimeValue);
            throw new Error('Ошибка преобразования даты в ISO формат: ' + error.message);
        }
        
        // Всегда отправляем duration_minutes (он обязателен в форме)
        data.duration_minutes = parseInt(durationValue);
        
        // topic может быть пустым
        data.topic = (topicValue && topicValue.trim()) ? topicValue.trim() : null;
        
        // status обязателен в форме
        data.status = statusValue;

        // Проверяем, что datetime действительно валидный
        if (!data.datetime || typeof data.datetime !== 'string') {
            throw new Error('Дата и время не могут быть пустыми');
        }
        
        console.log('Отправка данных для обновления занятия:', JSON.stringify(data, null, 2));
        console.log('Исходные значения формы:', {
            datetimeValue,
            durationValue,
            topicValue,
            statusValue
        });
        console.log('Типы данных:', {
            datetime: typeof data.datetime,
            datetime_value: data.datetime,
            duration_minutes: typeof data.duration_minutes,
            topic: typeof data.topic,
            status: typeof data.status
        });
        const result = await apiPut(`/api/lessons/${lessonId}`, data);
        console.log('Результат обновления:', result);
        
        showMessage('Занятие успешно обновлено!', 'success');
        hideEditLessonForm();
        loadLessons();

    } catch (error) {
        console.error('Ошибка обновления занятия:', error);
        const errorMessage = error.message || 'Неизвестная ошибка';
        showMessage(`Ошибка обновления занятия: ${errorMessage}`, 'error');
    }
}

// Изменить статус занятия
async function updateLessonStatus(lessonId, newStatus) {
    try {
        // Используем PATCH эндпоинт для изменения статуса (status передаётся как query параметр)
        const url = `${API_BASE_URL}/api/lessons/${lessonId}/status?status=${encodeURIComponent(newStatus)}`;
        const token = getToken();
        const response = await fetch(url, {
            method: 'PATCH',
            headers: {
                'Authorization': `Bearer ${token}`,
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: 'Ошибка сервера' }));
            throw new Error(error.detail || `HTTP error! status: ${response.status}`);
        }
        
        await response.json(); // Читаем ответ для завершения запроса
        showMessage('Статус занятия обновлён!', 'success');
        // Не перезагружаем сразу, чтобы UI был отзывчивым
        setTimeout(() => loadLessons(), 300);
    } catch (error) {
        console.error('Ошибка изменения статуса:', error);
        showMessage(`Ошибка изменения статуса: ${error.message}`, 'error');
        loadLessons(); // Перезагружаем, чтобы вернуть старое значение
    }
}

// Отменить занятие
async function cancelLesson(lessonId) {
    if (!confirm('Вы уверены, что хотите отменить это занятие?')) {
        return;
    }

    try {
        await apiDelete(`/api/lessons/${lessonId}`);
        showMessage('Занятие отменено', 'success');
        loadLessons();
    } catch (error) {
        showMessage(`Ошибка отмены занятия: ${error.message}`, 'error');
    }
}

// Повторить создание Zoom
async function retryZoom(lessonId) {
    try {
        await apiPost(`/api/lessons/${lessonId}/retry-zoom`, {});
        showMessage('Zoom конференция создана', 'success');
        loadLessons();
    } catch (error) {
        showMessage(`Ошибка создания Zoom: ${error.message}`, 'error');
    }
}

