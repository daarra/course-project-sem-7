// Загрузка списка преподавателей
async function loadTeachers() {
    const listEl = document.getElementById('teachers-list');
    listEl.innerHTML = '<p>Загрузка...</p>';

    try {
        const teachers = await apiGet('/api/users/teachers');

        if (teachers.length === 0) {
            listEl.innerHTML = '<p>Преподавателей не найдено</p>';
            return;
        }

        let html = `
            <table>
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>ФИО</th>
                        <th>Email</th>
                        <th>Телефон</th>
                        <th>Специализация</th>
                    </tr>
                </thead>
                <tbody>
        `;

        teachers.forEach(teacher => {
            html += `
                <tr>
                    <td>${teacher.id}</td>
                    <td>${teacher.full_name}</td>
                    <td>${teacher.email}</td>
                    <td>${teacher.phone || '-'}</td>
                    <td>${teacher.specialization || '-'}</td>
                </tr>
            `;
        });

        html += '</tbody></table>';
        listEl.innerHTML = html;

    } catch (error) {
        listEl.innerHTML = `<p style="color: red;">Ошибка загрузки: ${error.message}</p>`;
        showMessage('Ошибка загрузки преподавателей', 'error');
    }
}

// Загрузка списка учеников
async function loadStudents() {
    const listEl = document.getElementById('students-list');
    listEl.innerHTML = '<p>Загрузка...</p>';

    try {
        const students = await apiGet('/api/users/students');

        if (students.length === 0) {
            listEl.innerHTML = '<p>Учеников не найдено</p>';
            return;
        }

        let html = `
            <table>
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>ФИО</th>
                        <th>Email</th>
                        <th>Телефон</th>
                        <th>Уровень</th>
                    </tr>
                </thead>
                <tbody>
        `;

        students.forEach(student => {
            html += `
                <tr>
                    <td>${student.id}</td>
                    <td>${student.full_name}</td>
                    <td>${student.email}</td>
                    <td>${student.phone || '-'}</td>
                    <td>${student.english_level || '-'}</td>
                </tr>
            `;
        });

        html += '</tbody></table>';
        listEl.innerHTML = html;

    } catch (error) {
        listEl.innerHTML = `<p style="color: red;">Ошибка загрузки: ${error.message}</p>`;
        showMessage('Ошибка загрузки учеников', 'error');
    }
}

// Показать форму создания преподавателя
function showCreateTeacherForm() {
    document.getElementById('create-teacher-form').style.display = 'block';
}

// Скрыть форму создания преподавателя
function hideCreateTeacherForm() {
    document.getElementById('create-teacher-form').style.display = 'none';
    document.getElementById('create-teacher-form').querySelector('form').reset();
}

// Создать преподавателя
async function createTeacher(event) {
    event.preventDefault();

    try {
        const data = {
            full_name: document.getElementById('teacher-name').value,
            email: document.getElementById('teacher-email').value,
            phone: document.getElementById('teacher-phone').value || null,
            specialization: document.getElementById('teacher-specialization').value || null,
            experience_years: null,
        };

        await apiPost('/api/users/teachers', data);
        showMessage('Преподаватель успешно создан!', 'success');
        hideCreateTeacherForm();
        loadTeachers();

    } catch (error) {
        showMessage(`Ошибка создания преподавателя: ${error.message}`, 'error');
    }
}

// Показать форму создания ученика
function showCreateStudentForm() {
    document.getElementById('create-student-form').style.display = 'block';
}

// Скрыть форму создания ученика
function hideCreateStudentForm() {
    document.getElementById('create-student-form').style.display = 'none';
    document.getElementById('create-student-form').querySelector('form').reset();
}

// Создать ученика
async function createStudent(event) {
    event.preventDefault();

    try {
        const data = {
            full_name: document.getElementById('student-name').value,
            email: document.getElementById('student-email').value,
            phone: document.getElementById('student-phone').value || null,
            english_level: document.getElementById('student-level').value || null,
        };

        await apiPost('/api/users/students', data);
        showMessage('Ученик успешно создан!', 'success');
        hideCreateStudentForm();
        loadStudents();

    } catch (error) {
        showMessage(`Ошибка создания ученика: ${error.message}`, 'error');
    }
}


