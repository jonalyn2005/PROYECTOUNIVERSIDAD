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
const logoutBtn = document.getElementById('logoutBtn');
let chart = null;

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

fetchStudentOverview();
setInterval(fetchStudentOverview, 30000);
