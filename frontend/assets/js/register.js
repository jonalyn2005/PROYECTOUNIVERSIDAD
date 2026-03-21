const registerForm = document.getElementById('registerForm');
const registerRole = document.getElementById('registerRole');
const registerMessage = document.getElementById('registerMessage');
const studentFields = document.getElementById('studentFields');
const parentFields = document.getElementById('parentFields');

const startCameraBtn = document.getElementById('startCameraBtn');
const captureFaceBtn = document.getElementById('captureFaceBtn');
const faceVideo = document.getElementById('faceVideo');
const faceCanvas = document.getElementById('faceCanvas');
const faceMessage = document.getElementById('faceMessage');

const state = {
    stream: null,
    faceSignature: '',
};

function toggleRoleFields() {
    const role = registerRole.value;
    const isStudent = role === 'estudiante';
    studentFields.classList.toggle('hidden', !isStudent);
    parentFields.classList.toggle('hidden', isStudent);
}

async function startCamera(event) {
    event.preventDefault();
    try {
        state.stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        faceVideo.srcObject = state.stream;
        faceMessage.textContent = 'Camara activa. Puedes capturar el rostro.';
    } catch (error) {
        faceMessage.textContent = 'No fue posible acceder a la camara.';
    }
}

function computeFaceSignature() {
    const width = faceVideo.videoWidth || 640;
    const height = faceVideo.videoHeight || 480;
    faceCanvas.width = width;
    faceCanvas.height = height;
    const context = faceCanvas.getContext('2d');
    context.drawImage(faceVideo, 0, 0, width, height);

    const cropSize = Math.floor(Math.min(width, height) * 0.55);
    const startX = Math.floor((width - cropSize) / 2);
    const startY = Math.floor((height - cropSize) / 2);

    const sampleSize = 8;
    const sampleCanvas = document.createElement('canvas');
    sampleCanvas.width = sampleSize;
    sampleCanvas.height = sampleSize;
    const sampleCtx = sampleCanvas.getContext('2d');
    sampleCtx.drawImage(faceCanvas, startX, startY, cropSize, cropSize, 0, 0, sampleSize, sampleSize);

    const imageData = sampleCtx.getImageData(0, 0, sampleSize, sampleSize).data;
    let signature = '';
    for (let i = 0; i < imageData.length; i += 4) {
        const gray = Math.round((imageData[i] + imageData[i + 1] + imageData[i + 2]) / 3);
        signature += Math.floor(gray / 16).toString(16);
    }
    return signature;
}

function captureFace(event) {
    event.preventDefault();
    if (!faceVideo.srcObject) {
        faceMessage.textContent = 'Activa la camara primero.';
        return;
    }
    state.faceSignature = computeFaceSignature();
    faceMessage.textContent = 'Rostro capturado. Se enviara durante el registro.';
}

function buildPayload() {
    const role = registerRole.value;
    const payload = {
        role,
        full_name: document.getElementById('fullName').value.trim(),
        email: document.getElementById('email').value.trim(),
        password: document.getElementById('password').value.trim(),
        face_signature: state.faceSignature,
    };

    if (role === 'estudiante') {
        payload.student_code = document.getElementById('studentCode').value.trim();
        payload.grade_level = document.getElementById('gradeLevel').value.trim();
        payload.group_name = document.getElementById('groupName').value.trim();
        payload.guardian_name = document.getElementById('guardianName').value.trim();
        payload.guardian_email = document.getElementById('guardianEmail').value.trim();
    } else {
        payload.student_identifier = document.getElementById('studentIdentifier').value.trim();
        payload.relation = document.getElementById('relation').value.trim();
    }

    return payload;
}

async function submitRegister(event) {
    event.preventDefault();
    const payload = buildPayload();

    const response = await fetch('/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
    });
    const data = await response.json();
    registerMessage.textContent = data.message;

    if (response.ok && data.status === 'ok') {
        registerMessage.textContent = `${data.message}. Usuario sugerido: ${data.user.username}`;
        setTimeout(() => {
            window.location.href = '/login';
        }, 1200);
    }
}

registerRole.addEventListener('change', toggleRoleFields);
startCameraBtn.addEventListener('click', startCamera);
captureFaceBtn.addEventListener('click', captureFace);
registerForm.addEventListener('submit', submitRegister);

toggleRoleFields();
