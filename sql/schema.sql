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

CREATE TABLE parent_student_links (
    id INT AUTO_INCREMENT PRIMARY KEY,
    parent_user_id INT NOT NULL,
    student_id INT NOT NULL,
    relationship VARCHAR(80) DEFAULT 'padre',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_parent_student (parent_user_id, student_id),
    CONSTRAINT fk_parent_link_parent FOREIGN KEY (parent_user_id) REFERENCES usuarios(id),
    CONSTRAINT fk_parent_link_student FOREIGN KEY (student_id) REFERENCES estudiantes(id)
);

CREATE TABLE teacher_feedback (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    teacher_id INT NOT NULL,
    teaching_quality TINYINT NOT NULL,
    clarity TINYINT NOT NULL,
    support_level TINYINT NOT NULL,
    organization_level TINYINT NOT NULL,
    motivation_level TINYINT NOT NULL,
    overall_score DECIMAL(4,2) NOT NULL,
    comment TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_teacher_feedback_student FOREIGN KEY (student_id) REFERENCES estudiantes(id),
    CONSTRAINT fk_teacher_feedback_teacher FOREIGN KEY (teacher_id) REFERENCES docentes(id)
);

CREATE TABLE chat_messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    from_user_id INT NOT NULL,
    to_user_id INT NOT NULL,
    message TEXT NOT NULL,
    is_read BOOLEAN DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_chat_from_user FOREIGN KEY (from_user_id) REFERENCES usuarios(id),
    CONSTRAINT fk_chat_to_user FOREIGN KEY (to_user_id) REFERENCES usuarios(id)
);

CREATE TABLE system_settings (
    setting_key VARCHAR(120) PRIMARY KEY,
    setting_value TEXT,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE academic_periods (
    id INT AUTO_INCREMENT PRIMARY KEY,
    period_name VARCHAR(80) NOT NULL UNIQUE,
    start_date DATE NULL,
    end_date DATE NULL,
    is_active BOOLEAN DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE notification_rules (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role_id INT NOT NULL,
    channel ENUM('dashboard', 'email', 'system') NOT NULL DEFAULT 'dashboard',
    event_key VARCHAR(120) NOT NULL,
    is_enabled BOOLEAN DEFAULT TRUE,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_role_channel_event (role_id, channel, event_key),
    CONSTRAINT fk_notification_rule_role FOREIGN KEY (role_id) REFERENCES roles(id)
);

CREATE TABLE subject_evaluation_params (
    id INT AUTO_INCREMENT PRIMARY KEY,
    subject_id INT NOT NULL UNIQUE,
    min_passing_score DECIMAL(4,2) DEFAULT 7.00,
    warning_threshold DECIMAL(4,2) DEFAULT 6.00,
    weight_exam DECIMAL(5,2) DEFAULT 0.50,
    weight_tasks DECIMAL(5,2) DEFAULT 0.30,
    weight_project DECIMAL(5,2) DEFAULT 0.20,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_subject_eval_subject FOREIGN KEY (subject_id) REFERENCES materias(id)
);

CREATE TABLE settings_audit_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    actor_username VARCHAR(120) NOT NULL,
    action_key VARCHAR(120) NOT NULL,
    target_key VARCHAR(160) NOT NULL,
    details TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO roles (name, description) VALUES
('administrador', 'Gestion total del sistema'),
('coordinador', 'Supervision academica y docente'),
('docente', 'Registro de evaluaciones y seguimiento de grupo'),
('estudiante', 'Consulta de rendimiento y progreso'),
('padre de familia', 'Seguimiento de hijos y alertas');
