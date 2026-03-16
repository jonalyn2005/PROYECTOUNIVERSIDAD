# Arquitectura propuesta

## Capas

- Frontend SPA ligera en HTML, TailwindCSS y JavaScript.
- Backend REST con FastAPI para autenticacion, analitica y orquestacion de IA.
- MySQL como base de datos relacional principal.
- Integracion futura de FaceID via WebRTC en cliente y OpenCV/FaceNet en backend.

## Modulos

- Autenticacion segura con login tradicional, recuperacion y flujo FaceID.
- Evaluacion academica de estudiantes y gestion historica.
- Evaluacion docente con indicadores de calidad, cumplimiento y resultados.
- Panel de padres con alertas y observaciones.
- Notificaciones inteligentes multicanal.
- Asistente virtual IA embebido en la interfaz.

## Integraciones sugeridas

- FaceID: OpenCV, face_recognition o TensorFlow + FaceNet.
- IA conversacional: Azure OpenAI, OpenAI API o servicio institucional.
- Correos: SMTP, SendGrid o Microsoft Graph.
