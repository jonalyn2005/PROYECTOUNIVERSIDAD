# EduVision 360

Sistema web moderno para evaluar el rendimiento academico de estudiantes y el desempeno de docentes en instituciones educativas.

## Incluye

- Landing page publica e informativa de la institucion.
- Login independiente con autenticacion por credenciales.
- Registro publico para alumno y padre de familia con vinculacion academica.
- Redireccion automatica por rol (administrador, alumno, padre de familia).
- Panel de docente con ranking, analitica y percepcion estudiantil.
- Panel de administrador con gestion academica, indicadores y notificaciones.
- Modulo de configuracion del sistema (institucion, parametros y periodos).
- Panel del alumno con materias, calificaciones, promedio, historial y progreso.
- Flujo FaceID con camara del navegador y endpoint listo para integracion real.
- Panel de monitoreo para padres con seguimiento de hijos y alertas.
- Chat interno entre alumnos, padres, docentes y administracion.
- Analitica de rendimiento estudiantil y docente.
- Notificaciones automaticas enviadas desde administracion.
- Asistente virtual IA (endpoint y base de interfaz disponibles para ampliar).
- Esquema relacional MySQL.

## Stack

- Frontend: HTML, TailwindCSS, JavaScript, Chart.js.
- Backend: Python con servidor HTTP estandar.
- Base de datos: MySQL diseniada en `sql/schema.sql`.
- Integraciones previstas: OpenCV, FaceNet, proveedor IA.

## Ejecutar

1. Crear entorno virtual de Python.
2. Configurar variables basadas en `.env.example`.
3. Iniciar el servidor con `python backend/app/main.py`.
4. Abrir `http://127.0.0.1:8000`.

## Rutas de interfaz

- `/` pagina principal publica (landing)
- `/login` login del sistema
- `/registro` registro publico (alumno/padre)
- `/admin` panel de administrador
- `/docente` panel de docente
- `/alumno` panel de estudiante
- `/padre` panel de padre de familia

## Endpoints principales

- `POST /api/auth/login` autenticacion y redireccion por rol
- `POST /api/auth/face-login` autenticacion facial (opcional)
- `POST /api/auth/face-register` registro/actualizacion de firma facial por usuario
- `POST /api/auth/register` registro de alumno/padre y vinculacion academica
- `POST /api/auth/password-recovery` recuperacion de contrasena
- `GET /api/admin/overview` datos dinamicos del panel administrador
- `GET /api/admin/catalogs` catalogos para formularios CRUD admin
- `GET /api/teacher/overview?username=...` datos dinamicos del panel docente
- `GET /api/student/overview?username=...` datos dinamicos del panel alumno
- `GET /api/parent/overview?username=...` datos dinamicos del panel padres
- `GET /api/chat/contacts?username=...` contactos habilitados para chat interno
- `GET /api/chat/messages?username=...&peer=...` historial de chat entre usuarios
- `POST /api/chat/send` envio de mensajes internos
- `POST /api/teacher/feedback` evaluacion docente por estudiantes
- `POST /api/admin/notifications/send` envio de avisos institucionales
- `GET /api/admin/settings` obtener configuracion del sistema
- `POST /api/admin/settings/update` actualizar parametros del sistema
- `POST /api/admin/periods` crear periodo academico
- `POST /api/admin/periods/activate` activar periodo academico
- `POST /api/admin/notification-rules` configurar reglas de notificacion por rol/canal/evento
- `POST /api/admin/notification-rules/delete` eliminar regla de notificacion
- `POST /api/admin/notification-policy/update` actualizar politica horaria y eventos criticos
- `POST /api/admin/subject-params` configurar parametros de evaluacion por materia
- `POST /api/admin/users` crear usuarios
- `POST /api/admin/subjects` crear materias
- `POST /api/admin/evaluations` crear evaluaciones
- `POST /api/admin/grades` registrar calificaciones
- `GET /api/admin/reports/students.csv` exportar reporte estudiantil
- `GET /api/admin/reports/teachers.csv` exportar reporte docente
- `GET /api/parent/reports/children.csv?username=...` exportar reporte de hijos

## Flujo FaceID implementado

1. En `/login`, activar camara.
2. Registrar firma facial con `Registrar FaceID`.
3. Iniciar sesion con `Login con FaceID`.
4. El backend compara firma facial almacenada en MySQL y redirige por rol.

Nota: el backend ya intenta usar MySQL real via `DATABASE_URL`. Si no puede conectar o no hay datos suficientes, cambia automaticamente a modo demo sin romper la interfaz.

## Estado de base de datos

- Endpoint de estado: `/api/system/db-status`
- Fuente de datos en dashboard: `config.db_source` dentro de `/api/dashboard/overview` (`mysql` o `demo`).

## Activar MySQL real

1. Definir credenciales admin en `.env`: `MYSQL_ADMIN_USER` y `MYSQL_ADMIN_PASSWORD`.
2. Ejecutar bootstrap: `python scripts/bootstrap_mysql.py`.
3. Verificar/ajustar `DATABASE_URL` en `.env`.
4. Reiniciar servidor y validar `http://127.0.0.1:8000/api/system/db-status`.

Ejemplo de `DATABASE_URL`:

`mysql+pymysql://usuario:password@localhost:3306/edu_analytics`

Si el estado devuelve `connected: false`, el dashboard permanece disponible en modo demo para no interrumpir la operacion.

Credenciales iniciales de prueba (seed):

- Coordinador: `coordinador.academico` / `coordinador123`
- Admin: `admin` / `admin123`
- Docente: `sofia.mendoza` / `docente123`
- Estudiante: `lucia.herrera` / `estudiante123`

## Estado del FaceID

La interfaz ya captura video con WebRTC y envia un frame al backend. El endpoint responde con una verificacion demo y deja claro el punto de integracion para embeddings faciales persistidos en MySQL.

## Siguiente integracion recomendada

- Reemplazar la respuesta demo del endpoint `/api/auth/face-login` por comparacion real con OpenCV/FaceNet.
- Completar datos productivos en MySQL para reemplazar totalmente el fallback demo del dashboard.
- Sustituir el asistente demo por un proveedor real de IA con control de roles.
