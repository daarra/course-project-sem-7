// Рендеринг списка оплат
function renderPayments(payments, listEl) {
    if (payments.length === 0) {
        listEl.innerHTML = `
            <div class="empty-state">
                <div class="empty-state-icon">💸</div>
                <div class="empty-state-text">Оплат не найдено</div>
            </div>
        `;
        return;
    }

    // Отображаем в виде таблицы
    let html = `
        <div class="table-container">
            <table>
                <thead>
                    <tr>
                        <th>Ученик</th>
                        <th>Сумма</th>
                        <th>Способ оплаты</th>
                        <th>Дата оплаты</th>
                        <th>Статус</th>
                    </tr>
                </thead>
                <tbody>
    `;
    
    payments.forEach(payment => {
        html += `
            <tr>
                <td><strong>${payment.student_name || '—'}</strong></td>
                <td><strong>${payment.amount.toLocaleString('ru-RU')} ₽</strong></td>
                <td>${payment.payment_method || '—'}</td>
                <td>${formatDateTime(payment.payment_date)}</td>
                <td><span class="status-badge ${getStatusClass(payment.status)}">${getStatusText(payment.status)}</span></td>
            </tr>
        `;
    });
    
    html += '</tbody></table></div>';
    listEl.innerHTML = html;
}

// Загрузка списка оплат
async function loadPayments() {
    const listEl = document.getElementById('payments-list');
    listEl.innerHTML = '<p>Загрузка...</p>';

    try {
        // Получаем текущего пользователя и его роль
        let currentUser = null;
        let userRole = null;
        if (typeof getCurrentUser === 'function') {
            currentUser = await getCurrentUser();
            userRole = currentUser ? currentUser.role : null;
        }

        let endpoint = '/api/payments?';
        const params = [];
        
        // Преподаватель видит оплаты только по своим занятиям
        // Для этого сначала получаем занятия преподавателя, затем фильтруем оплаты
        if (userRole === 'teacher' && currentUser && currentUser.related_teacher_id) {
            // Получаем все занятия преподавателя
            const teacherLessons = await apiGet(`/api/lessons?teacher_id=${currentUser.related_teacher_id}`);
            if (teacherLessons.length > 0) {
                // Получаем оплаты по занятиям преподавателя
                const lessonIds = teacherLessons.map(l => l.id);
                // Поскольку API не поддерживает фильтрацию по нескольким lesson_id сразу,
                // получаем все оплаты и фильтруем на клиенте (или можно добавить фильтр на бэкенде)
                // Для простоты: получаем оплаты по каждому занятию отдельно
                const allPayments = [];
                for (const lessonId of lessonIds) {
                    try {
                        const lessonPayments = await apiGet(`/api/payments?lesson_id=${lessonId}`);
                        allPayments.push(...lessonPayments);
                    } catch (e) {
                        console.error(`Ошибка загрузки оплат для занятия ${lessonId}:`, e);
                    }
                }
                // Удаляем дубликаты по id
                const uniquePayments = Array.from(new Map(allPayments.map(p => [p.id, p])).values());
                renderPayments(uniquePayments, listEl);
                return;
            } else {
                // Если у преподавателя нет занятий, показываем пустой список
                listEl.innerHTML = `
                    <div class="empty-state">
                        <div class="empty-state-icon">💸</div>
                        <div class="empty-state-text">Оплат не найдено</div>
                    </div>
                `;
                return;
            }
        }
        
        // Ученик видит только свои оплаты (где student_id = related_student_id)
        if (userRole === 'student' && currentUser && currentUser.related_student_id) {
            params.push(`student_id=${currentUser.related_student_id}`);
        }
        
        endpoint += params.join('&');
        const payments = await apiGet(endpoint);
        renderPayments(payments, listEl);

    } catch (error) {
        listEl.innerHTML = `<p style="color: red;">Ошибка загрузки: ${error.message}</p>`;
        showMessage('Ошибка загрузки оплат', 'error');
    }
}

// Показать форму создания оплаты
function showCreatePaymentForm() {
    document.getElementById('create-payment-form').style.display = 'block';
}

// Скрыть форму создания оплаты
function hideCreatePaymentForm() {
    document.getElementById('create-payment-form').style.display = 'none';
    document.getElementById('create-payment-form').querySelector('form').reset();
}

// Создать оплату
async function createPayment(event) {
    event.preventDefault();

    try {
        const data = {
            lesson_id: parseInt(document.getElementById('payment-lesson-id').value),
            amount: parseFloat(document.getElementById('payment-amount').value),
            payment_method: document.getElementById('payment-method').value,
            payment_date: new Date(document.getElementById('payment-date').value).toISOString(),
            status: document.getElementById('payment-status').value,
        };

        await apiPost('/api/payments', data);
        showMessage('Оплата успешно создана!', 'success');
        hideCreatePaymentForm();
        loadPayments();

    } catch (error) {
        showMessage(`Ошибка создания оплаты: ${error.message}`, 'error');
    }
}


