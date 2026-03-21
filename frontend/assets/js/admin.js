const session = JSON.parse(localStorage.getItem('eduvision_session') || '{}');
if (!session.user) {
    window.location.href = '/login';
}

const adminRoles = ['administrador', 'coordinador', 'docente'];
if (!adminRoles.includes((session.user.role || '').toLowerCase())) {
    window.location.href = '/login';
}

const adminWelcome = document.getElementById('adminWelcome');
const dbMode = document.getElementById('dbMode');
const metricGrid = document.getElementById('metricGrid');
const userTableBody = document.getElementById('userTableBody');
const evalTableBody = document.getElementById('evalTableBody');
const subjectTableBody = document.getElementById('subjectTableBody');
const notificationList = document.getElementById('notificationList');
const countUsers = document.getElementById('countUsers');
const countStudents = document.getElementById('countStudents');
const countTeachers = document.getElementById('countTeachers');
const countSubjects = document.getElementById('countSubjects');
const logoutBtn = document.getElementById('logoutBtn');
const sendNotificationForm = document.getElementById('sendNotificationForm');
const sendMessageStatus = document.getElementById('sendMessageStatus');
const createUserForm = document.getElementById('createUserForm');
const subjectForm = document.getElementById('subjectForm');
const evaluationForm = document.getElementById('evaluationForm');
const gradeForm = document.getElementById('gradeForm');
const userSearchInput = document.getElementById('userSearchInput');
const userRoleFilter = document.getElementById('userRoleFilter');
const userStatusFilter = document.getElementById('userStatusFilter');
const evalSearchInput = document.getElementById('evalSearchInput');
const evalPeriodFilter = document.getElementById('evalPeriodFilter');
const evalSubjectFilter = document.getElementById('evalSubjectFilter');

const userRole = document.getElementById('userRole');
const evalSubject = document.getElementById('evalSubject');
const evalTeacher = document.getElementById('evalTeacher');
const gradeEvaluation = document.getElementById('gradeEvaluation');
const gradeStudent = document.getElementById('gradeStudent');

const userFormStatus = document.getElementById('userFormStatus');
const subjectFormStatus = document.getElementById('subjectFormStatus');
const evaluationFormStatus = document.getElementById('evaluationFormStatus');
const gradeFormStatus = document.getElementById('gradeFormStatus');
const spaNavItems = document.querySelectorAll('.nav-item[data-section]');
const spaSections = document.querySelectorAll('[data-spa-section]');
const systemSettingsForm = document.getElementById('systemSettingsForm');
const systemSettingsStatus = document.getElementById('systemSettingsStatus');
const periodForm = document.getElementById('periodForm');
const periodFormStatus = document.getElementById('periodFormStatus');
const periodList = document.getElementById('periodList');
const notificationRuleForm = document.getElementById('notificationRuleForm');
const notificationRuleStatus = document.getElementById('notificationRuleStatus');
const notificationRuleList = document.getElementById('notificationRuleList');
const notificationPolicyForm = document.getElementById('notificationPolicyForm');
const notificationPolicyStatus = document.getElementById('notificationPolicyStatus');
const clearRuleBtn = document.getElementById('clearRuleBtn');
const subjectParamForm = document.getElementById('subjectParamForm');
const subjectParamStatus = document.getElementById('subjectParamStatus');
const subjectParamList = document.getElementById('subjectParamList');
const auditLogList = document.getElementById('auditLogList');

const charts = {};
const catalogs = { roles: [], students: [], teachers: [], subjects: [], evaluations: [] };
const state = {
    users: [],
    evaluations: [],
    subjects: [],
    notificationRules: [],
};

function setActiveSection(sectionName) {
    spaSections.forEach((section) => {
        section.classList.toggle('hidden', section.dataset.spaSection !== sectionName);
    });
    spaNavItems.forEach((item) => {
        item.classList.toggle('active', item.dataset.section === sectionName);
    });
}

function createMetricCard(metric) {
    const trendClass = metric.trend === 'up' ? 'text-emerald-600' : metric.trend === 'down' ? 'text-rose-600' : 'text-amber-600';
    return `
        <article class="metric-card rounded-[1.75rem] p-5 shadow-soft">
            <p class="text-xs font-semibold uppercase tracking-[0.35em] text-slate-400">${metric.label}</p>
            <div class="mt-4 flex items-end justify-between gap-3">
                <p class="text-3xl font-extrabold text-slate-950">${metric.value}</p>
                <span class="text-xs font-semibold ${trendClass}">${metric.change}</span>
            </div>
        </article>
    `;
}

function createUserRow(user) {
    const active = Number(user.is_active) === 1;
    return `
        <tr>
            <td class="px-4 py-3 font-medium text-slate-900">${user.full_name}</td>
            <td class="px-4 py-3 text-slate-600">${user.username}</td>
            <td class="px-4 py-3 text-slate-600">${user.email}</td>
            <td class="px-4 py-3 text-slate-600">${user.role_name}</td>
            <td class="px-4 py-3 ${active ? 'text-emerald-700' : 'text-rose-700'}">${active ? 'Activo' : 'Inactivo'}</td>
            <td class="px-4 py-3">
                <div class="flex gap-2">
                    <button class="rounded-xl border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-700" data-action="edit-user" data-id="${user.id}">Editar</button>
                    <button class="rounded-xl border border-rose-200 px-3 py-1 text-xs font-semibold text-rose-700" data-action="delete-user" data-id="${user.id}">Eliminar</button>
                </div>
            </td>
        </tr>
    `;
}

function createEvalRow(item) {
    return `
        <tr>
            <td class="px-4 py-3 font-medium text-slate-900">${item.title}</td>
            <td class="px-4 py-3 text-slate-600">${item.period}</td>
            <td class="px-4 py-3 text-slate-600">${item.subject}</td>
            <td class="px-4 py-3 text-slate-600">${item.teacher}</td>
            <td class="px-4 py-3">
                <div class="flex gap-2">
                    <button class="rounded-xl border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-700" data-action="edit-eval" data-id="${item.id}">Editar</button>
                    <button class="rounded-xl border border-rose-200 px-3 py-1 text-xs font-semibold text-rose-700" data-action="delete-eval" data-id="${item.id}">Eliminar</button>
                </div>
            </td>
        </tr>
    `;
}

function createSubjectRow(item) {
    return `
        <tr>
            <td class="px-4 py-3 font-medium text-slate-900">${item.name}</td>
            <td class="px-4 py-3 text-slate-600">${item.code}</td>
            <td class="px-4 py-3 text-slate-600">${item.credits}</td>
            <td class="px-4 py-3">
                <div class="flex gap-2">
                    <button class="rounded-xl border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-700" data-action="edit-subject" data-id="${item.id}">Editar</button>
                    <button class="rounded-xl border border-rose-200 px-3 py-1 text-xs font-semibold text-rose-700" data-action="delete-subject" data-id="${item.id}">Eliminar</button>
                </div>
            </td>
        </tr>
    `;
}

function createNotificationItem(item) {
    return `
        <article class="rounded-2xl border border-slate-200 bg-white p-4">
            <div class="flex items-center justify-between">
                <p class="font-semibold text-slate-900">${item.title}</p>
                <span class="pill">${item.channel}</span>
            </div>
            <p class="mt-2 text-sm text-slate-600">${item.message}</p>
        </article>
    `;
}

function createPeriodItem(item, activePeriodName) {
    const isActive = Boolean(item.is_active) || String(item.period_name) === String(activePeriodName || '');
    return `
        <article class="rounded-2xl border border-slate-200 bg-white p-3">
            <div class="flex items-center justify-between gap-2">
                <div>
                    <p class="font-semibold text-slate-900">${item.period_name}</p>
                    <p class="text-xs text-slate-500">${item.start_date || 'Sin fecha inicio'} - ${item.end_date || 'Sin fecha fin'}</p>
                </div>
                <button class="rounded-xl border ${isActive ? 'border-emerald-300 text-emerald-700' : 'border-slate-200 text-slate-700'} px-3 py-1 text-xs font-semibold" data-action="activate-period" data-id="${item.id}">${isActive ? 'Activo' : 'Activar'}</button>
            </div>
        </article>
    `;
}

function createNotificationRuleItem(item) {
    return `
        <article class="rounded-2xl border border-slate-200 bg-white p-3 text-sm">
            <div class="flex items-center justify-between gap-2">
                <p class="font-semibold text-slate-900">${item.role_name} · ${item.event_key}</p>
                <span class="pill">${item.channel}</span>
            </div>
            <p class="mt-1 ${Number(item.is_enabled) === 1 ? 'text-emerald-700' : 'text-rose-700'}">${Number(item.is_enabled) === 1 ? 'Activa' : 'Inactiva'}</p>
            <div class="mt-2 flex gap-2">
                <button class="rounded-xl border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-700" data-action="edit-rule" data-id="${item.id}">Editar</button>
                <button class="rounded-xl border border-rose-200 px-3 py-1 text-xs font-semibold text-rose-700" data-action="delete-rule" data-id="${item.id}">Eliminar</button>
            </div>
        </article>
    `;
}

function createSubjectParamItem(item) {
    return `
        <article class="rounded-2xl border border-slate-200 bg-white p-3 text-sm">
            <p class="font-semibold text-slate-900">${item.subject_name} (${item.subject_code})</p>
            <p class="mt-1 text-slate-600">Aprobacion: ${item.min_passing_score} · Alerta: ${item.warning_threshold}</p>
            <p class="mt-1 text-slate-600">Pesos E/T/P: ${item.weight_exam} / ${item.weight_tasks} / ${item.weight_project}</p>
        </article>
    `;
}

function createAuditLogItem(item) {
    return `
        <article class="rounded-2xl border border-slate-200 bg-white p-3 text-sm">
            <div class="flex items-center justify-between gap-2">
                <p class="font-semibold text-slate-900">${item.action_key}</p>
                <span class="pill">${item.actor_username}</span>
            </div>
            <p class="mt-1 text-slate-700">${item.target_key}</p>
            <p class="mt-1 text-slate-600">${item.details || ''}</p>
            <p class="mt-1 text-xs text-slate-500">${item.created_at || ''}</p>
        </article>
    `;
}

function fillSelect(select, options, placeholder, mapper) {
    const firstOption = `<option value="">${placeholder}</option>`;
    const rest = options.map((item) => mapper(item)).join('');
    select.innerHTML = firstOption + rest;
}

function fillUniqueSelect(select, values, placeholder) {
    const uniqueValues = [...new Set(values)].filter(Boolean).sort();
    select.innerHTML = `<option value="">${placeholder}</option>` + uniqueValues.map((value) => `<option value="${value}">${value}</option>`).join('');
}

function hydrateCatalogs(data) {
    catalogs.roles = data.roles || [];
    catalogs.students = data.students || [];
    catalogs.teachers = data.teachers || [];
    catalogs.subjects = data.subjects || [];
    catalogs.evaluations = data.evaluations || [];

    fillSelect(userRole, catalogs.roles, 'Rol', (item) => `<option value="${item.id}">${item.name}</option>`);
    fillSelect(userRoleFilter, catalogs.roles, 'Todos los roles', (item) => `<option value="${String(item.name).toLowerCase()}">${item.name}</option>`);
    fillSelect(evalSubject, catalogs.subjects, 'Materia', (item) => `<option value="${item.id}">${item.name} (${item.code})</option>`);
    fillSelect(evalTeacher, catalogs.teachers, 'Docente', (item) => `<option value="${item.id}">${item.name} (${item.employee_code})</option>`);
    fillSelect(gradeEvaluation, catalogs.evaluations, 'Evaluacion', (item) => `<option value="${item.id}">${item.title} - ${item.period}</option>`);
    fillSelect(gradeStudent, catalogs.students, 'Estudiante', (item) => `<option value="${item.id}">${item.name} (${item.student_code})</option>`);
    fillSelect(evalSubjectFilter, catalogs.subjects, 'Todas las materias', (item) => `<option value="${String(item.name).toLowerCase()}">${item.name}</option>`);
    fillSelect(document.getElementById('ruleRole'), catalogs.roles, 'Selecciona rol', (item) => `<option value="${item.id}">${item.name}</option>`);
    fillSelect(document.getElementById('paramSubject'), catalogs.subjects, 'Selecciona materia', (item) => `<option value="${item.id}">${item.name} (${item.code})</option>`);
    fillUniqueSelect(evalPeriodFilter, (state.evaluations || []).map((item) => item.period), 'Todos los periodos');
}

function renderFilteredUsers() {
    const search = userSearchInput.value.trim().toLowerCase();
    const role = userRoleFilter.value.trim().toLowerCase();
    const status = userStatusFilter.value.trim().toLowerCase();

    const filtered = state.users.filter((user) => {
        const matchesSearch = !search
            || String(user.full_name).toLowerCase().includes(search)
            || String(user.username).toLowerCase().includes(search)
            || String(user.email).toLowerCase().includes(search);
        const matchesRole = !role || String(user.role_name).toLowerCase() === role;
        const userStatus = Number(user.is_active) === 1 ? 'activo' : 'inactivo';
        const matchesStatus = !status || userStatus === status;
        return matchesSearch && matchesRole && matchesStatus;
    });

    userTableBody.innerHTML = filtered.map(createUserRow).join('');
}

function renderFilteredEvaluations() {
    const search = evalSearchInput.value.trim().toLowerCase();
    const period = evalPeriodFilter.value.trim().toLowerCase();
    const subject = evalSubjectFilter.value.trim().toLowerCase();

    const filtered = state.evaluations.filter((item) => {
        const matchesSearch = !search
            || String(item.title).toLowerCase().includes(search)
            || String(item.subject).toLowerCase().includes(search)
            || String(item.teacher).toLowerCase().includes(search);
        const matchesPeriod = !period || String(item.period).toLowerCase() === period;
        const matchesSubject = !subject || String(item.subject).toLowerCase() === subject;
        return matchesSearch && matchesPeriod && matchesSubject;
    });

    evalTableBody.innerHTML = filtered.map(createEvalRow).join('');
}

function renderSubjects() {
    subjectTableBody.innerHTML = state.subjects.map(createSubjectRow).join('');
}

function buildCharts(data) {
    if (charts.subjectChart) {
        charts.subjectChart.destroy();
        charts.periodChart.destroy();
    }

    charts.subjectChart = new Chart(document.getElementById('subjectChart'), {
        type: 'bar',
        data: {
            labels: data.subject_analytics.labels,
            datasets: [{
                data: data.subject_analytics.series,
                backgroundColor: ['#0f5cc0', '#0ea5e9', '#16a34a', '#f59e0b', '#6366f1'],
                borderRadius: 14,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, suggestedMax: 10 } },
        },
    });

    charts.periodChart = new Chart(document.getElementById('periodChart'), {
        type: 'line',
        data: {
            labels: data.period_comparison.labels,
            datasets: [{
                data: data.period_comparison.series,
                borderColor: '#0f5cc0',
                backgroundColor: 'rgba(14,165,233,0.15)',
                fill: true,
                tension: 0.35,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, suggestedMax: 10 } },
        },
    });
}

async function fetchAdminOverview() {
    const [overviewResponse, catalogResponse] = await Promise.all([
        fetch('/api/admin/overview'),
        fetch('/api/admin/catalogs'),
    ]);
    const data = await overviewResponse.json();
    const catalogData = await catalogResponse.json();

    adminWelcome.textContent = `Panel institucional de ${session.user.full_name}`;
    dbMode.textContent = `DB: ${data.dashboard.config.db_source}`;

    metricGrid.innerHTML = data.dashboard.metrics.map(createMetricCard).join('');
    state.users = data.users || [];
    state.evaluations = data.recent_evaluations || [];
    state.subjects = catalogData.subjects || [];

    renderFilteredUsers();
    renderFilteredEvaluations();
    renderSubjects();

    notificationList.innerHTML = data.dashboard.notifications.map(createNotificationItem).join('');
    hydrateCatalogs(catalogData);

    countUsers.textContent = data.counts.usuarios || 0;
    countStudents.textContent = data.counts.estudiantes || 0;
    countTeachers.textContent = data.counts.docentes || 0;
    countSubjects.textContent = data.counts.materias || 0;

    buildCharts(data.dashboard);
}

async function fetchSystemSettings() {
    const response = await fetch('/api/admin/settings');
    const data = await response.json();

    document.getElementById('institutionName').value = data.institution_name || '';
    document.getElementById('institutionEmail').value = data.institution_email || '';
    document.getElementById('institutionPhone').value = data.institution_phone || '';
    document.getElementById('evaluationScale').value = data.evaluation_scale || '';
    document.getElementById('passingScore').value = data.passing_score || '';
    document.getElementById('notificationsEnabled').value = String(data.notifications_enabled || 'true');
    document.getElementById('faceThreshold').value = data.face_threshold || '';

    const periods = data.periods || [];
    periodList.innerHTML = periods.map((item) => createPeriodItem(item, data.active_period)).join('');
    document.getElementById('quietHoursStart').value = data.quiet_hours_start || '22:00';
    document.getElementById('quietHoursEnd').value = data.quiet_hours_end || '06:00';
    document.getElementById('criticalEvents').value = data.critical_events || 'alerta_bajo_rendimiento,aviso_critico';
    state.notificationRules = data.notification_rules || [];
    notificationRuleList.innerHTML = (data.notification_rules || []).map(createNotificationRuleItem).join('');
    subjectParamList.innerHTML = (data.subject_params || []).map(createSubjectParamItem).join('');
    auditLogList.innerHTML = (data.audit_logs || []).map(createAuditLogItem).join('');
}

async function sendFormJson(url, payload, statusElement, onSuccess) {
    const response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
    });
    const data = await response.json();
    statusElement.textContent = data.message;
    if (response.ok && typeof onSuccess === 'function') {
        onSuccess();
    }
    return { ok: response.ok, data };
}

async function handleCreateUser(event) {
    event.preventDefault();
    await sendFormJson(
        '/api/admin/users',
        {
            full_name: document.getElementById('userFullName').value.trim(),
            email: document.getElementById('userEmail').value.trim(),
            username: document.getElementById('userUsername').value.trim(),
            password: document.getElementById('userPassword').value.trim(),
            role_id: Number(userRole.value),
        },
        userFormStatus,
        () => {
            createUserForm.reset();
            fetchAdminOverview();
        },
    );
}

async function handleCreateSubject(event) {
    event.preventDefault();
    await sendFormJson(
        '/api/admin/subjects',
        {
            name: document.getElementById('subjectName').value.trim(),
            code: document.getElementById('subjectCode').value.trim(),
            credits: Number(document.getElementById('subjectCredits').value || 1),
        },
        subjectFormStatus,
        () => {
            subjectForm.reset();
            fetchAdminOverview();
        },
    );
}

async function handleCreateEvaluation(event) {
    event.preventDefault();
    await sendFormJson(
        '/api/admin/evaluations',
        {
            title: document.getElementById('evalTitle').value.trim(),
            period: document.getElementById('evalPeriod').value.trim(),
            subject_id: Number(evalSubject.value),
            teacher_id: Number(evalTeacher.value),
            weight: Number(document.getElementById('evalWeight').value || 1),
        },
        evaluationFormStatus,
        () => {
            evaluationForm.reset();
            fetchAdminOverview();
        },
    );
}

async function handleCreateGrade(event) {
    event.preventDefault();
    await sendFormJson(
        '/api/admin/grades',
        {
            evaluation_id: Number(gradeEvaluation.value),
            student_id: Number(gradeStudent.value),
            score: Number(document.getElementById('gradeScore').value || 0),
            feedback: document.getElementById('gradeFeedback').value.trim(),
        },
        gradeFormStatus,
        () => {
            gradeForm.reset();
            fetchAdminOverview();
        },
    );
}

async function handleUserTableClick(event) {
    const button = event.target.closest('button[data-action]');
    if (!button) {
        return;
    }

    const action = button.dataset.action;
    const id = Number(button.dataset.id);
    const user = state.users.find((item) => Number(item.id) === id);
    if (!user) {
        return;
    }

    if (action === 'delete-user') {
        if (!window.confirm(`Eliminar usuario ${user.full_name}?`)) {
            return;
        }
        await sendFormJson('/api/admin/users/delete', { id }, userFormStatus, fetchAdminOverview);
        return;
    }

    if (action === 'edit-user') {
        const full_name = window.prompt('Nombre completo', user.full_name) || user.full_name;
        const email = window.prompt('Correo', user.email) || user.email;
        const username = window.prompt('Usuario', user.username) || user.username;
        const role_id_input = window.prompt('ID de rol', String(user.role_id || '')) || String(user.role_id || '');
        const is_active = window.confirm('Aceptar para usuario activo. Cancelar para inactivo.');

        await sendFormJson(
            '/api/admin/users/update',
            {
                id,
                full_name,
                email,
                username,
                role_id: Number(role_id_input || 0),
                is_active,
            },
            userFormStatus,
            fetchAdminOverview,
        );
    }
}

async function handleEvalTableClick(event) {
    const button = event.target.closest('button[data-action]');
    if (!button) {
        return;
    }

    const action = button.dataset.action;
    const id = Number(button.dataset.id);
    const item = state.evaluations.find((evaluation) => Number(evaluation.id) === id);
    if (!item) {
        return;
    }

    if (action === 'delete-eval') {
        if (!window.confirm(`Eliminar evaluacion ${item.title}?`)) {
            return;
        }
        await sendFormJson('/api/admin/evaluations/delete', { id }, evaluationFormStatus, fetchAdminOverview);
        return;
    }

    if (action === 'edit-eval') {
        const title = window.prompt('Titulo de evaluacion', item.title) || item.title;
        const period = window.prompt('Periodo', item.period) || item.period;
        const subject_id = Number(window.prompt('ID materia', String(item.subject_id || '')) || item.subject_id || 0);
        const teacher_id = Number(window.prompt('ID docente', String(item.teacher_id || '')) || item.teacher_id || 0);
        const weight = Number(window.prompt('Peso', String(item.weight || 1)) || item.weight || 1);

        await sendFormJson(
            '/api/admin/evaluations/update',
            { id, title, period, subject_id, teacher_id, weight },
            evaluationFormStatus,
            fetchAdminOverview,
        );
    }
}

async function handleSubjectTableClick(event) {
    const button = event.target.closest('button[data-action]');
    if (!button) {
        return;
    }

    const action = button.dataset.action;
    const id = Number(button.dataset.id);
    const item = state.subjects.find((subject) => Number(subject.id) === id);
    if (!item) {
        return;
    }

    if (action === 'delete-subject') {
        if (!window.confirm(`Eliminar materia ${item.name}?`)) {
            return;
        }
        await sendFormJson('/api/admin/subjects/delete', { id }, subjectFormStatus, fetchAdminOverview);
        return;
    }

    if (action === 'edit-subject') {
        const name = window.prompt('Nombre de materia', item.name) || item.name;
        const code = window.prompt('Codigo de materia', item.code) || item.code;
        const credits = Number(window.prompt('Creditos', String(item.credits || 1)) || item.credits || 1);

        await sendFormJson('/api/admin/subjects/update', { id, name, code, credits }, subjectFormStatus, fetchAdminOverview);
    }
}

async function handleSendNotification(event) {
    event.preventDefault();
    const title = document.getElementById('notifyTitle').value.trim() || 'Aviso institucional';
    const message = document.getElementById('notifyMessage').value.trim();
    const target_role = document.getElementById('notifyRole').value;

    const response = await fetch('/api/admin/notifications/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, message, target_role }),
    });
    const data = await response.json();
    sendMessageStatus.textContent = data.message;

    if (response.ok) {
        document.getElementById('notifyMessage').value = '';
        fetchAdminOverview();
    }
}

async function handleUpdateSystemSettings(event) {
    event.preventDefault();
    await sendFormJson(
        '/api/admin/settings/update',
        {
            institution_name: document.getElementById('institutionName').value.trim(),
            institution_email: document.getElementById('institutionEmail').value.trim(),
            institution_phone: document.getElementById('institutionPhone').value.trim(),
            evaluation_scale: document.getElementById('evaluationScale').value.trim(),
            passing_score: document.getElementById('passingScore').value.trim(),
            notifications_enabled: document.getElementById('notificationsEnabled').value,
            face_threshold: document.getElementById('faceThreshold').value.trim(),
            actor: session.user.username,
        },
        systemSettingsStatus,
        fetchSystemSettings,
    );
}

async function handleCreatePeriod(event) {
    event.preventDefault();
    await sendFormJson(
        '/api/admin/periods',
        {
            period_name: document.getElementById('periodName').value.trim(),
            start_date: document.getElementById('periodStart').value || null,
            end_date: document.getElementById('periodEnd').value || null,
            is_active: document.getElementById('periodIsActive').checked,
            actor: session.user.username,
        },
        periodFormStatus,
        () => {
            periodForm.reset();
            fetchSystemSettings();
        },
    );
}

async function handlePeriodListClick(event) {
    const button = event.target.closest('button[data-action="activate-period"]');
    if (!button) {
        return;
    }
    const id = Number(button.dataset.id || 0);
    if (!id) {
        return;
    }
    await sendFormJson('/api/admin/periods/activate', { id, actor: session.user.username }, periodFormStatus, fetchSystemSettings);
}

async function handleNotificationRule(event) {
    event.preventDefault();
    const ruleId = Number(document.getElementById('ruleId').value || 0);
    await sendFormJson(
        '/api/admin/notification-rules',
        {
            id: ruleId || undefined,
            role_id: Number(document.getElementById('ruleRole').value || 0),
            channel: document.getElementById('ruleChannel').value,
            event_key: document.getElementById('ruleEvent').value,
            is_enabled: document.getElementById('ruleEnabled').checked,
            actor: session.user.username,
        },
        notificationRuleStatus,
        () => {
            document.getElementById('ruleId').value = '';
            fetchSystemSettings();
        },
    );
}

async function handleNotificationPolicy(event) {
    event.preventDefault();
    await sendFormJson(
        '/api/admin/notification-policy/update',
        {
            quiet_hours_start: document.getElementById('quietHoursStart').value,
            quiet_hours_end: document.getElementById('quietHoursEnd').value,
            critical_events: document.getElementById('criticalEvents').value.trim(),
            actor: session.user.username,
        },
        notificationPolicyStatus,
        fetchSystemSettings,
    );
}

async function handleNotificationRuleListClick(event) {
    const button = event.target.closest('button[data-action]');
    if (!button) {
        return;
    }

    const action = button.dataset.action;
    const id = Number(button.dataset.id || 0);
    const rule = state.notificationRules.find((item) => Number(item.id) === id);
    if (!rule) {
        return;
    }

    if (action === 'edit-rule') {
        document.getElementById('ruleId').value = String(rule.id);
        document.getElementById('ruleRole').value = String(rule.role_id);
        document.getElementById('ruleChannel').value = String(rule.channel);
        document.getElementById('ruleEvent').value = String(rule.event_key);
        document.getElementById('ruleEnabled').checked = Number(rule.is_enabled) === 1;
        notificationRuleStatus.textContent = 'Regla cargada para edicion';
        return;
    }

    if (action === 'delete-rule') {
        if (!window.confirm('Eliminar esta regla de notificacion?')) {
            return;
        }
        await sendFormJson(
            '/api/admin/notification-rules/delete',
            { id, actor: session.user.username },
            notificationRuleStatus,
            fetchSystemSettings,
        );
    }
}

function clearRuleSelection() {
    document.getElementById('ruleId').value = '';
    notificationRuleForm.reset();
    document.getElementById('ruleEnabled').checked = true;
    notificationRuleStatus.textContent = 'Formulario de regla reiniciado';
}

async function handleSubjectParams(event) {
    event.preventDefault();
    await sendFormJson(
        '/api/admin/subject-params',
        {
            subject_id: Number(document.getElementById('paramSubject').value || 0),
            min_passing_score: Number(document.getElementById('paramPassing').value || 7),
            warning_threshold: Number(document.getElementById('paramWarning').value || 6),
            weight_exam: Number(document.getElementById('paramWeightExam').value || 0.5),
            weight_tasks: Number(document.getElementById('paramWeightTasks').value || 0.3),
            weight_project: Number(document.getElementById('paramWeightProject').value || 0.2),
            actor: session.user.username,
        },
        subjectParamStatus,
        fetchSystemSettings,
    );
}

logoutBtn.addEventListener('click', () => {
    localStorage.removeItem('eduvision_session');
    window.location.href = '/login';
});
sendNotificationForm.addEventListener('submit', handleSendNotification);
createUserForm.addEventListener('submit', handleCreateUser);
subjectForm.addEventListener('submit', handleCreateSubject);
evaluationForm.addEventListener('submit', handleCreateEvaluation);
gradeForm.addEventListener('submit', handleCreateGrade);
userTableBody.addEventListener('click', handleUserTableClick);
evalTableBody.addEventListener('click', handleEvalTableClick);
subjectTableBody.addEventListener('click', handleSubjectTableClick);

userSearchInput.addEventListener('input', renderFilteredUsers);
userRoleFilter.addEventListener('change', renderFilteredUsers);
userStatusFilter.addEventListener('change', renderFilteredUsers);
evalSearchInput.addEventListener('input', renderFilteredEvaluations);
evalPeriodFilter.addEventListener('change', renderFilteredEvaluations);
evalSubjectFilter.addEventListener('change', renderFilteredEvaluations);
systemSettingsForm.addEventListener('submit', handleUpdateSystemSettings);
periodForm.addEventListener('submit', handleCreatePeriod);
periodList.addEventListener('click', handlePeriodListClick);
notificationRuleForm.addEventListener('submit', handleNotificationRule);
notificationPolicyForm.addEventListener('submit', handleNotificationPolicy);
notificationRuleList.addEventListener('click', handleNotificationRuleListClick);
clearRuleBtn.addEventListener('click', clearRuleSelection);
subjectParamForm.addEventListener('submit', handleSubjectParams);
spaNavItems.forEach((item) => {
    item.addEventListener('click', (event) => {
        event.preventDefault();
        setActiveSection(item.dataset.section || 'dashboard');
    });
});

fetchAdminOverview();
fetchSystemSettings();
setActiveSection('dashboard');
setInterval(fetchAdminOverview, 30000);
setInterval(fetchSystemSettings, 60000);
