const state = {
    dashboard: null,
    charts: {},
    stream: null,
};

const metricGrid = document.getElementById('metricGrid');
const notificationList = document.getElementById('notificationList');
const studentTableBody = document.getElementById('studentTableBody');
const teacherCards = document.getElementById('teacherCards');
const parentOverview = document.getElementById('parentOverview');
const loginMessage = document.getElementById('loginMessage');
const faceMessage = document.getElementById('faceMessage');
const assistantMessages = document.getElementById('assistantMessages');
const assistantPanel = document.getElementById('assistantPanel');
const assistantToggle = document.getElementById('assistantToggle');
const faceVideo = document.getElementById('faceVideo');
const faceCanvas = document.getElementById('faceCanvas');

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

function createNotificationItem(item) {
    return `
        <article class="rounded-3xl border border-slate-200 bg-white/90 p-4">
            <div class="flex items-center justify-between gap-3">
                <p class="font-semibold text-slate-900">${item.title}</p>
                <span class="rounded-full bg-sky-50 px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-sky-700">${item.channel}</span>
            </div>
            <p class="mt-2 text-sm text-slate-500">${item.message}</p>
        </article>
    `;
}

function createStudentRow(student) {
    return `
        <tr>
            <td class="px-4 py-4 font-semibold text-slate-900">${student.student}</td>
            <td class="px-4 py-4 text-slate-600">${student.grade_level}</td>
            <td class="px-4 py-4 text-slate-600">${student.average}</td>
            <td class="px-4 py-4 text-slate-600">${student.attendance}%</td>
            <td class="px-4 py-4"><span class="risk-badge risk-${student.risk_level}">${student.risk_level}</span></td>
        </tr>
    `;
}

function createTeacherCard(teacher) {
    const metrics = [
        ['Calidad', teacher.teaching_quality],
        ['Objetivos', teacher.goal_completion],
        ['Participacion', teacher.participation],
        ['Resultados', teacher.academic_results],
    ];

    const metricMarkup = metrics.map(([label, value]) => `
        <div>
            <div class="mb-2 flex items-center justify-between text-sm">
                <span class="text-slate-500">${label}</span>
                <span class="font-semibold text-slate-900">${value}%</span>
            </div>
            <div class="progress-bar"><span style="width:${value}%"></span></div>
        </div>
    `).join('');

    return `
        <article class="teacher-card shadow-soft">
            <p class="text-xs font-semibold uppercase tracking-[0.3em] text-slate-400">${teacher.subject}</p>
            <h4 class="mt-2 text-xl font-bold text-slate-950">${teacher.teacher}</h4>
            <div class="mt-5 space-y-4">${metricMarkup}</div>
        </article>
    `;
}

function renderParentOverview(overview) {
    parentOverview.innerHTML = `
        <div class="grid grid-cols-3 gap-4">
            <div class="rounded-3xl bg-white/10 p-4">
                <p class="text-xs uppercase tracking-[0.25em] text-white/60">Promedio</p>
                <p class="mt-2 text-3xl font-bold">${overview.average}</p>
            </div>
            <div class="rounded-3xl bg-white/10 p-4">
                <p class="text-xs uppercase tracking-[0.25em] text-white/60">Asistencia</p>
                <p class="mt-2 text-3xl font-bold">${overview.attendance}%</p>
            </div>
            <div class="rounded-3xl bg-white/10 p-4">
                <p class="text-xs uppercase tracking-[0.25em] text-white/60">Alertas</p>
                <p class="mt-2 text-3xl font-bold">${overview.alerts}</p>
            </div>
        </div>
        <div class="rounded-3xl bg-white/10 p-5">
            <p class="text-sm font-semibold text-white/75">Estudiante</p>
            <p class="mt-2 text-2xl font-bold">${overview.student}</p>
            <div class="mt-4 space-y-3 text-sm text-white/80">
                ${overview.observations.map((note) => `<p>• ${note}</p>`).join('')}
            </div>
        </div>
    `;
}

function buildCharts(data) {
    if (state.charts.subjectChart) {
        state.charts.subjectChart.destroy();
        state.charts.periodChart.destroy();
    }

    state.charts.subjectChart = new Chart(document.getElementById('subjectChart'), {
        type: 'bar',
        data: {
            labels: data.subject_analytics.labels,
            datasets: [{
                label: 'Promedio',
                data: data.subject_analytics.series,
                backgroundColor: ['#0f5cc0', '#0ea5e9', '#16a34a', '#f59e0b', '#7c3aed'],
                borderRadius: 16,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, suggestedMax: 10 } },
        },
    });

    state.charts.periodChart = new Chart(document.getElementById('periodChart'), {
        type: 'line',
        data: {
            labels: data.period_comparison.labels,
            datasets: [{
                label: 'Promedio institucional',
                data: data.period_comparison.series,
                fill: true,
                borderColor: '#0f5cc0',
                backgroundColor: 'rgba(14, 165, 233, 0.16)',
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

async function fetchDashboard() {
    const response = await fetch('/api/dashboard/overview');
    const data = await response.json();
    state.dashboard = data;

    metricGrid.innerHTML = data.metrics.map(createMetricCard).join('');
    notificationList.innerHTML = data.notifications.map(createNotificationItem).join('');
    studentTableBody.innerHTML = data.student_progress.map(createStudentRow).join('');
    teacherCards.innerHTML = data.teacher_performance.map(createTeacherCard).join('');
    renderParentOverview(data.parent_overview);
    buildCharts(data);
}

async function handleLogin(event) {
    event.preventDefault();
    const username = document.getElementById('username').value.trim();
    const password = document.getElementById('password').value.trim();

    const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
    });
    const data = await response.json();
    loginMessage.textContent = data.message;
}

async function handleRecovery() {
    const identifier = document.getElementById('username').value.trim();
    const response = await fetch('/api/auth/password-recovery', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: identifier }),
    });
    const data = await response.json();
    loginMessage.textContent = data.message;
}

async function startCamera() {
    try {
        state.stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        faceVideo.srcObject = state.stream;
        faceMessage.textContent = 'Camara activa. Puedes validar el rostro registrado.';
    } catch (error) {
        faceMessage.textContent = 'No fue posible acceder a la camara del dispositivo.';
    }
}

function captureImage() {
    const width = faceVideo.videoWidth || 640;
    const height = faceVideo.videoHeight || 480;
    faceCanvas.width = width;
    faceCanvas.height = height;
    const context = faceCanvas.getContext('2d');
    context.drawImage(faceVideo, 0, 0, width, height);
    return faceCanvas.toDataURL('image/jpeg', 0.85);
}

async function handleFaceLogin() {
    if (!faceVideo.srcObject) {
        faceMessage.textContent = 'Activa primero la camara para iniciar el reconocimiento facial.';
        return;
    }

    const username = document.getElementById('username').value.trim() || 'usuario.demo';
    const image = captureImage();
    const response = await fetch('/api/auth/face-login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, image }),
    });
    const data = await response.json();
    faceMessage.textContent = `${data.message}. Confianza: ${(data.confidence * 100).toFixed(0)}%.`;
}

function addMessage(role, text) {
    const bubble = document.createElement('div');
    bubble.className = `chat-bubble ${role}`;
    bubble.textContent = text;
    assistantMessages.appendChild(bubble);
    assistantMessages.scrollTop = assistantMessages.scrollHeight;
}

async function handleAssistant(event) {
    event.preventDefault();
    const input = document.getElementById('assistantInput');
    const role = document.getElementById('assistantRole').value;
    const message = input.value.trim();

    if (!message) {
        return;
    }

    addMessage('user', message);
    input.value = '';

    const response = await fetch('/api/assistant/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role, message }),
    });
    const data = await response.json();
    addMessage('assistant', data.answer);
}

function initAssistant() {
    addMessage('assistant', 'Puedo resumir progreso academico, detectar alertas y explicar indicadores a coordinadores, docentes y padres.');
}

function initDemoLogin() {
    document.getElementById('username').value = 'coordinador.academico';
    document.getElementById('password').value = 'demo1234';
    loginMessage.textContent = 'Credenciales demo cargadas.';
}

document.getElementById('loginForm').addEventListener('submit', handleLogin);
document.getElementById('recoveryBtn').addEventListener('click', handleRecovery);
document.getElementById('startCameraBtn').addEventListener('click', startCamera);
document.getElementById('faceLoginBtn').addEventListener('click', handleFaceLogin);
document.getElementById('assistantForm').addEventListener('submit', handleAssistant);
document.getElementById('demoLoginBtn').addEventListener('click', initDemoLogin);
assistantToggle.addEventListener('click', () => assistantPanel.classList.toggle('hidden'));

fetchDashboard();
initAssistant();
