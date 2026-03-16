const state = { stream: null };

const loginForm = document.getElementById('loginForm');
const recoveryBtn = document.getElementById('recoveryBtn');
const loginMessage = document.getElementById('loginMessage');
const startCameraBtn = document.getElementById('startCameraBtn');
const faceLoginBtn = document.getElementById('faceLoginBtn');
const faceRegisterBtn = document.getElementById('faceRegisterBtn');
const faceVideo = document.getElementById('faceVideo');
const faceCanvas = document.getElementById('faceCanvas');
const faceMessage = document.getElementById('faceMessage');

function saveSession(payload) {
    localStorage.setItem('eduvision_session', JSON.stringify(payload));
}

function redirectToPanel(path) {
    window.location.href = path || '/admin';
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

    if (response.ok && data.status === 'ok') {
        saveSession(data);
        setTimeout(() => redirectToPanel(data.redirect), 400);
    }
}

async function handleRecovery() {
    const username = document.getElementById('username').value.trim();
    const response = await fetch('/api/auth/password-recovery', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username }),
    });
    const data = await response.json();
    loginMessage.textContent = data.message;
}

async function startCamera() {
    try {
        state.stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        faceVideo.srcObject = state.stream;
        faceMessage.textContent = 'Camara activa. Puedes autenticar con FaceID.';
    } catch (error) {
        faceMessage.textContent = 'No fue posible acceder a la camara.';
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
        const hex = Math.floor(gray / 16).toString(16);
        signature += hex;
    }

    return signature;
}

async function handleFaceLogin(event) {
    event.preventDefault();
    if (!faceVideo.srcObject) {
        faceMessage.textContent = 'Activa primero la camara.';
        return;
    }

    const username = document.getElementById('username').value.trim() || 'coordinador.academico';
    const image = captureImage();
    const face_signature = computeFaceSignature();
    const response = await fetch('/api/auth/face-login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, image, face_signature }),
    });
    const data = await response.json();

    faceMessage.textContent = `${data.message}. Confianza: ${(data.confidence * 100).toFixed(0)}%`;
    if (response.ok && data.status === 'ok') {
        saveSession({
            status: 'ok',
            message: data.message,
            user: { username, full_name: username, role: data.role },
            redirect: data.redirect,
        });
        setTimeout(() => redirectToPanel(data.redirect), 600);
    }
}

async function handleFaceRegister(event) {
    event.preventDefault();
    if (!faceVideo.srcObject) {
        faceMessage.textContent = 'Activa primero la camara para registrar FaceID.';
        return;
    }

    const username = document.getElementById('username').value.trim();
    if (!username) {
        faceMessage.textContent = 'Ingresa usuario para registrar FaceID.';
        return;
    }

    const face_signature = computeFaceSignature();
    const response = await fetch('/api/auth/face-register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, face_signature }),
    });
    const data = await response.json();
    faceMessage.textContent = data.message;
}

loginForm.addEventListener('submit', handleLogin);
recoveryBtn.addEventListener('click', handleRecovery);
startCameraBtn.addEventListener('click', startCamera);
faceLoginBtn.addEventListener('click', handleFaceLogin);
faceRegisterBtn.addEventListener('click', handleFaceRegister);
