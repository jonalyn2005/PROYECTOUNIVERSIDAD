const session = JSON.parse(localStorage.getItem('eduvision_session') || '{}');
if (!session.user) {
    window.location.href = '/login';
}

if (!['estudiante', 'alumno'].includes((session.user.role || '').toLowerCase())) {
    window.location.href = '/login';
}

const studentName = document.getElementById('studentName');
const studentMeta = document.getElementById('studentMeta');
const studentAverage = document.getElementById('studentAverage');
const studentAttendance = document.getElementById('studentAttendance');
const subjectCount = document.getElementById('subjectCount');
const studentStatus = document.getElementById('studentStatus');
const subjectTableBody = document.getElementById('subjectTableBody');
const studentNotifList = document.getElementById('studentNotifList');
const teacherFeedbackForm = document.getElementById('teacherFeedbackForm');
const teacherSelect = document.getElementById('teacherSelect');
const feedbackMessage = document.getElementById('feedbackMessage');
const chatPeer = document.getElementById('chatPeer');
const chatMessages = document.getElementById('chatMessages');
const refreshChatBtn = document.getElementById('refreshChatBtn');
const chatForm = document.getElementById('chatForm');
const chatInput = document.getElementById('chatInput');
const logoutBtn = document.getElementById('logoutBtn');
const spaTabs = document.querySelectorAll('.spa-tab[data-section]');
const spaSections = document.querySelectorAll('[data-spa-section]');
let chart = null;

function setActiveSection(sectionName) {
    spaSections.forEach((section) => {
        section.classList.toggle('hidden', section.dataset.spaSection !== sectionName);
    });
    spaTabs.forEach((tab) => {
        const active = tab.dataset.section === sectionName;
        tab.classList.toggle('active', active);
        tab.classList.toggle('bg-sky-100', active);
    });
}

function createSubjectRow(item) {
    return `
        <tr>
            <td class="px-4 py-3 font-medium text-slate-900">${item.subject}</td>
            <td class="px-4 py-3 text-slate-600">${item.average}</td>
            <td class="px-4 py-3 text-slate-600">${item.feedback || 'Sin comentarios'}</td>
        </tr>
    `;
}

function createNotification(item) {
    return `
        <article class="rounded-2xl border border-slate-200 bg-white p-4">
            <p class="font-semibold text-slate-900">${item.title}</p>
            <p class="mt-2 text-sm text-slate-600">${item.message}</p>
        </article>
    `;
}

function renderMessages(items) {
    chatMessages.innerHTML = items
        .map((item) => {
            const me = item.from === 'me';
            return `
                <div class="${me ? 'text-right' : 'text-left'}">
                    <p class="inline-block max-w-[90%] rounded-2xl px-3 py-2 text-sm ${me ? 'bg-sky-600 text-white' : 'bg-white text-slate-700 border border-slate-200'}">${item.message}</p>
                </div>
            `;
        })
        .join('');
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function fetchTeachersCatalog() {
    const response = await fetch('/api/admin/catalogs');
    const data = await response.json();
    teacherSelect.innerHTML = '<option value="">Selecciona docente</option>';
    (data.teachers || []).forEach((item) => {
        const option = document.createElement('option');
        option.value = String(item.id);
        option.textContent = `${item.name} (${item.employee_code})`;
        teacherSelect.appendChild(option);
    });
}

async function submitTeacherFeedback(event) {
    event.preventDefault();
    const payload = {
        student_username: session.user.username,
        teacher_id: Number(teacherSelect.value || 0),
        teaching_quality: Number(document.getElementById('scoreTeaching').value || 0),
        clarity: Number(document.getElementById('scoreClarity').value || 0),
        support_level: Number(document.getElementById('scoreSupport').value || 0),
        organization_level: Number(document.getElementById('scoreOrganization').value || 0),
        motivation_level: Number(document.getElementById('scoreMotivation').value || 0),
        comment: document.getElementById('feedbackComment').value.trim(),
    };

    const response = await fetch('/api/teacher/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
    });
    const data = await response.json();
    feedbackMessage.textContent = data.message;
    if (response.ok && data.status === 'ok') {
        teacherFeedbackForm.reset();
    }
}

async function fetchChatContacts() {
    const username = encodeURIComponent(session.user.username || 'lucia.herrera');
    const response = await fetch(`/api/chat/contacts?username=${username}`);
    const data = await response.json();
    chatPeer.innerHTML = '<option value="">Selecciona docente</option>';
    (data.contacts || []).forEach((item) => {
        const option = document.createElement('option');
        option.value = item.username;
        option.textContent = `${item.full_name} (${item.role_name})`;
        chatPeer.appendChild(option);
    });
}

async function fetchMessages() {
    const peer = chatPeer.value;
    if (!peer) {
        chatMessages.innerHTML = '<p class="text-sm text-slate-500">Selecciona un docente para iniciar chat.</p>';
        return;
    }
    const username = encodeURIComponent(session.user.username || 'lucia.herrera');
    const peerParam = encodeURIComponent(peer);
    const response = await fetch(`/api/chat/messages?username=${username}&peer=${peerParam}`);
    const data = await response.json();
    renderMessages(data.messages || []);
}

async function sendMessage(event) {
    event.preventDefault();
    const peer = chatPeer.value;
    const message = chatInput.value.trim();
    if (!peer || !message) {
        return;
    }

    const response = await fetch('/api/chat/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ from_username: session.user.username, to_username: peer, message }),
    });

    if (response.ok) {
        chatInput.value = '';
        await fetchMessages();
    }
}

function renderChart(periodData) {
    if (chart) {
        chart.destroy();
    }

    chart = new Chart(document.getElementById('periodChart'), {
        type: 'line',
        data: {
            labels: periodData.labels,
            datasets: [{
                data: periodData.series,
                borderColor: '#0f5cc0',
                backgroundColor: 'rgba(14,165,233,0.14)',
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

async function fetchStudentOverview() {
    const username = encodeURIComponent(session.user.username || 'lucia.herrera');
    const response = await fetch(`/api/student/overview?username=${username}`);
    const data = await response.json();

    studentName.textContent = data.student.name;
    studentMeta.textContent = `Curso ${data.student.grade_level}`;
    studentAverage.textContent = data.student.average;
    studentAttendance.textContent = `${data.student.attendance}%`;
    subjectCount.textContent = data.subjects.length;

    if (Number(data.student.average) < 7 || Number(data.student.attendance) < 85) {
        studentStatus.textContent = 'En seguimiento';
        studentStatus.classList.remove('text-emerald-600');
        studentStatus.classList.add('text-amber-600');
    }

    subjectTableBody.innerHTML = data.subjects.map(createSubjectRow).join('');
    studentNotifList.innerHTML = data.notifications.map(createNotification).join('');
    renderChart(data.period_comparison);
}

logoutBtn.addEventListener('click', () => {
    localStorage.removeItem('eduvision_session');
    window.location.href = '/login';
});

teacherFeedbackForm.addEventListener('submit', submitTeacherFeedback);
chatPeer.addEventListener('change', fetchMessages);
refreshChatBtn.addEventListener('click', fetchMessages);
chatForm.addEventListener('submit', sendMessage);
spaTabs.forEach((tab) => {
    tab.addEventListener('click', () => setActiveSection(tab.dataset.section || 'resumen'));
});

fetchStudentOverview();
fetchTeachersCatalog();
fetchChatContacts();
setActiveSection('resumen');
setInterval(fetchStudentOverview, 30000);
setInterval(fetchMessages, 12000);
