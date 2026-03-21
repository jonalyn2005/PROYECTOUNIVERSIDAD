const session = JSON.parse(localStorage.getItem('eduvision_session') || '{}');
if (!session.user) {
    window.location.href = '/login';
}

const parentRoles = ['padre', 'padre de familia'];
if (!parentRoles.includes((session.user.role || '').toLowerCase())) {
    window.location.href = '/login';
}

const parentName = document.getElementById('parentName');
const parentEmail = document.getElementById('parentEmail');
const childrenGrid = document.getElementById('childrenGrid');
const parentNotifList = document.getElementById('parentNotifList');
const chatPeer = document.getElementById('chatPeer');
const chatMessages = document.getElementById('chatMessages');
const refreshChatBtn = document.getElementById('refreshChatBtn');
const chatForm = document.getElementById('chatForm');
const chatInput = document.getElementById('chatInput');
const logoutBtn = document.getElementById('logoutBtn');
const parentExportBtn = document.getElementById('parentExportBtn');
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

function createChildCard(child) {
    const alertsColor = child.alerts > 0 ? 'text-rose-700' : 'text-emerald-700';
    return `
        <article class="rounded-3xl border border-slate-200 bg-white p-5">
            <div class="flex items-center justify-between">
                <h3 class="text-xl font-bold text-slate-950">${child.name}</h3>
                <span class="pill">${child.group || ''}</span>
            </div>
            <div class="mt-4 grid grid-cols-3 gap-3 text-sm">
                <div class="rounded-2xl bg-slate-50 p-3"><p class="text-slate-500">Promedio</p><p class="font-bold text-slate-900">${child.average}</p></div>
                <div class="rounded-2xl bg-slate-50 p-3"><p class="text-slate-500">Asistencia</p><p class="font-bold text-slate-900">${child.attendance}%</p></div>
                <div class="rounded-2xl bg-slate-50 p-3"><p class="text-slate-500">Alertas</p><p class="font-bold ${alertsColor}">${child.alerts}</p></div>
            </div>
            <div class="mt-4 space-y-2 text-sm text-slate-600">
                ${child.observations.map((item) => `<p>• ${item}</p>`).join('')}
            </div>
        </article>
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

async function fetchChatContacts() {
    const username = encodeURIComponent(session.user.username || 'maria.herrera');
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
    const username = encodeURIComponent(session.user.username || 'maria.herrera');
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

async function fetchParentOverview() {
    const username = encodeURIComponent(session.user.username || 'maria.herrera');
    const response = await fetch(`/api/parent/overview?username=${username}`);
    const data = await response.json();

    parentName.textContent = data.parent.name;
    parentEmail.textContent = data.parent.email;
    childrenGrid.innerHTML = data.children.map(createChildCard).join('');
    parentNotifList.innerHTML = data.notifications.map(createNotification).join('');
}

logoutBtn.addEventListener('click', () => {
    localStorage.removeItem('eduvision_session');
    window.location.href = '/login';
});

fetchParentOverview();
fetchChatContacts();
setInterval(fetchParentOverview, 30000);
setInterval(fetchMessages, 12000);

parentExportBtn.addEventListener('click', (event) => {
    event.preventDefault();
    const username = encodeURIComponent(session.user.username || 'maria.herrera');
    window.location.href = `/api/parent/reports/children.csv?username=${username}`;
});

chatPeer.addEventListener('change', fetchMessages);
refreshChatBtn.addEventListener('click', fetchMessages);
chatForm.addEventListener('submit', sendMessage);
spaTabs.forEach((tab) => {
    tab.addEventListener('click', () => setActiveSection(tab.dataset.section || 'seguimiento'));
});
setActiveSection('seguimiento');
