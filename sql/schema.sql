CREATE DATABASE IF NOT EXISTS edu_analytics CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE edu_analytics;

CREATE TABLE roles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE,
    description VARCHAR(255)
);

CREATE TABLE usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role_id INT NOT NULL,
    full_name VARCHAR(160) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE,
    username VARCHAR(80) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    last_login DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_usuario_role FOREIGN KEY (role_id) REFERENCES roles(id)
);

CREATE TABLE estudiantes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    student_code VARCHAR(40) NOT NULL UNIQUE,
    grade_level VARCHAR(40) NOT NULL,
    group_name VARCHAR(40) NOT NULL,
    guardian_name VARCHAR(160),
    guardian_email VARCHAR(160),
    CONSTRAINT fk_estudiante_usuario FOREIGN KEY (user_id) REFERENCES usuarios(id)
);

CREATE TABLE docentes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    employee_code VARCHAR(40) NOT NULL UNIQUE,
    specialty VARCHAR(120) NOT NULL,
    CONSTRAINT fk_docente_usuario FOREIGN KEY (user_id) REFERENCES usuarios(id)
);

CREATE TABLE materias (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    code VARCHAR(30) NOT NULL UNIQUE,
    credits INT DEFAULT 1
);

CREATE TABLE evaluaciones (
    id INT AUTO_INCREMENT PRIMARY KEY,
    subject_id INT NOT NULL,
    teacher_id INT NOT NULL,
    title VARCHAR(140) NOT NULL,
    period VARCHAR(40) NOT NULL,
    weight DECIMAL(5,2) DEFAULT 1.00,
    scheduled_at DATETIME NULL,
    CONSTRAINT fk_evaluacion_materia FOREIGN KEY (subject_id) REFERENCES materias(id),
    CONSTRAINT fk_evaluacion_docente FOREIGN KEY (teacher_id) REFERENCES docentes(id)
);

CREATE TABLE calificaciones (
    id INT AUTO_INCREMENT PRIMARY KEY,
    evaluation_id INT NOT NULL,
    student_id INT NOT NULL,
    score DECIMAL(5,2) NOT NULL,
    feedback TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_calificacion_evaluacion FOREIGN KEY (evaluation_id) REFERENCES evaluaciones(id),
    CONSTRAINT fk_calificacion_estudiante FOREIGN KEY (student_id) REFERENCES estudiantes(id)
);

CREATE TABLE asistencias (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    subject_id INT NOT NULL,
    status ENUM('presente', 'ausente', 'tarde', 'justificado') NOT NULL,
    recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_asistencia_estudiante FOREIGN KEY (student_id) REFERENCES estudiantes(id),
    CONSTRAINT fk_asistencia_materia FOREIGN KEY (subject_id) REFERENCES materias(id)
);

CREATE TABLE notificaciones (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(140) NOT NULL,
    message TEXT NOT NULL,
    channel ENUM('system', 'email', 'dashboard') NOT NULL,
    is_read BOOLEAN DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_notificacion_usuario FOREIGN KEY (user_id) REFERENCES usuarios(id)
);

CREATE TABLE reconocimiento_facial (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    encoding_hash VARCHAR(255) NOT NULL,
    provider VARCHAR(80) DEFAULT 'FaceNet',
    last_verified_at DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_facial_usuario FOREIGN KEY (user_id) REFERENCES usuarios(id)
);

INSERT INTO roles (name, description) VALUES
('administrador', 'Gestion total del sistema'),
('coordinador', 'Supervision academica y docente'),
('docente', 'Registro de evaluaciones y seguimiento de grupo'),
('estudiante', 'Consulta de rendimiento y progreso'),
('padre de familia', 'Seguimiento de hijos y alertas');
