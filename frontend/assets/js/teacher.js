const session = JSON.parse(localStorage.getItem('eduvision_session') || '{}');
if (!session.user) {
    window.location.href = '/login';
}

if (!['docente'].includes((session.user.role || '').toLowerCase())) {
    window.location.href = '/login';
}

const teacherName = document.getElementById('teacherName');
const teacherSpecialty = document.getElementById('teacherSpecialty');
const teacherAvg = document.getElementById('teacherAvg');
const teacherEvalCount = document.getElementById('teacherEvalCount');
const teacherFeedbackScore = document.getElementById('teacherFeedbackScore');
const teacherRank = document.getElementById('teacherRank');
const teacherLeaderboardBody = document.getElementById('teacherLeaderboardBody');
const feedbackDimensions = document.getElementById('feedbackDimensions');
const teacherNotifList = document.getElementById('teacherNotifList');
const chatPeer = document.getElementById('chatPeer');
const chatMessages = document.getElementById('chatMessages');
const refreshChatBtn = document.getElementById('refreshChatBtn');
const chatForm = document.getElementById('chatForm');
const chatInput = document.getElementById('chatInput');
const logoutBtn = document.getElementById('logoutBtn');
const spaTabs = document.querySelectorAll('.spa-tab[data-section]');
const spaSections = document.querySelectorAll('[data-spa-section]');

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

function createLeaderboardRow(item) {
    return `
        <tr>
            <td class="px-4 py-3 font-semibold text-slate-900">#${item.position}</td>
            <td class="px-4 py-3 text-slate-700">${item.teacher}</td>
            <td class="px-4 py-3 text-slate-700">${item.score}</td>
        </tr>
    `;
}

function createNotification(item) {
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

function renderDimensionCards(data) {
    const entries = [
        ['Calidad de ensenanza', data.teaching_quality],
        ['Claridad', data.clarity],
        ['Disponibilidad', data.support_level],
        ['Organizacion', data.organization_level],
        ['Motivacion', data.motivation_level],
    ];
    feedbackDimensions.innerHTML = entries
        .map(([label, value]) => `
            <article class="rounded-2xl border border-slate-200 bg-white p-3">
                <p class="text-slate-500">${label}</p>
                <p class="mt-1 text-xl font-bold text-slate-900">${value || 0}</p>
            </article>
        `)
        .join('');
}

async function fetchTeacherOverview() {
    const username = encodeURIComponent(session.user.username || 'sofia.mendoza');
    const response = await fetch(`/api/teacher/overview?username=${username}`);
    const data = await response.json();

    teacherName.textContent = data.teacher.name;
    teacherSpecialty.textContent = `Especialidad: ${data.teacher.specialty}`;
    teacherAvg.textContent = data.metrics.group_average;
    teacherEvalCount.textContent = data.metrics.evaluations_count;
    teacherFeedbackScore.textContent = data.metrics.feedback_score;
    teacherRank.textContent = data.metrics.rank_position;

    teacherLeaderboardBody.innerHTML = data.leaderboard.map(createLeaderboardRow).join('');
    teacherNotifList.innerHTML = data.notifications.map(createNotification).join('');
    renderDimensionCards(data.feedback_dimensions);
}

async function fetchChatContacts() {
    const username = encodeURIComponent(session.user.username || 'sofia.mendoza');
    const response = await fetch(`/api/chat/contacts?username=${username}`);
    const data = await response.json();

    chatPeer.innerHTML = '<option value="">Selecciona un contacto</option>';
    (data.contacts || []).forEach((item) => {
        const option = document.createElement('option');
        option.value = item.username;
        option.textContent = `${item.full_name} (${item.role_name})`;
        chatPeer.appendChild(option);
    });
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

async function fetchMessages() {
    const peer = chatPeer.value;
    if (!peer) {
        chatMessages.innerHTML = '<p class="text-sm text-slate-500">Selecciona un contacto para iniciar chat.</p>';
        return;
    }

    const username = encodeURIComponent(session.user.username || 'sofia.mendoza');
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
        body: JSON.stringify({
            from_username: session.user.username,
            to_username: peer,
            message,
        }),
    });

    if (response.ok) {
        chatInput.value = '';
        await fetchMessages();
    }
}

logoutBtn.addEventListener('click', () => {
    localStorage.removeItem('eduvision_session');
    window.location.href = '/login';
});
chatPeer.addEventListener('change', fetchMessages);
refreshChatBtn.addEventListener('click', fetchMessages);
chatForm.addEventListener('submit', sendMessage);
spaTabs.forEach((tab) => {
    tab.addEventListener('click', () => setActiveSection(tab.dataset.section || 'resumen'));
});

fetchTeacherOverview();
fetchChatContacts();
setActiveSection('resumen');
setInterval(fetchTeacherOverview, 30000);
setInterval(fetchMessages, 12000);
