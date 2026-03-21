USE edu_analytics;

-- Limpieza controlada para recargar datos demo
SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE reconocimiento_facial;
TRUNCATE TABLE chat_messages;
TRUNCATE TABLE teacher_feedback;
TRUNCATE TABLE parent_student_links;
TRUNCATE TABLE settings_audit_log;
TRUNCATE TABLE subject_evaluation_params;
TRUNCATE TABLE notification_rules;
TRUNCATE TABLE academic_periods;
TRUNCATE TABLE system_settings;
TRUNCATE TABLE notificaciones;
TRUNCATE TABLE asistencias;
TRUNCATE TABLE calificaciones;
TRUNCATE TABLE evaluaciones;
TRUNCATE TABLE materias;
TRUNCATE TABLE docentes;
TRUNCATE TABLE estudiantes;
TRUNCATE TABLE usuarios;
SET FOREIGN_KEY_CHECKS = 1;

INSERT INTO usuarios (role_id, full_name, email, username, hashed_password, is_active)
VALUES
    ((SELECT id FROM roles WHERE name = 'administrador' LIMIT 1), 'Admin EduVision', 'admin@eduvision.local', 'admin', SHA2('admin123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'coordinador' LIMIT 1), 'Carla Coordinacion', 'coordinacion@eduvision.local', 'coordinador.academico', SHA2('coordinador123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'docente' LIMIT 1), 'Sofia Mendoza', 'sofia.mendoza@eduvision.local', 'sofia.mendoza', SHA2('docente123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'docente' LIMIT 1), 'Carlos Mejia', 'carlos.mejia@eduvision.local', 'carlos.mejia', SHA2('docente123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'docente' LIMIT 1), 'Ana Torres', 'ana.torres@eduvision.local', 'ana.torres', SHA2('docente123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'estudiante' LIMIT 1), 'Lucia Herrera', 'lucia.herrera@eduvision.local', 'lucia.herrera', SHA2('estudiante123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'estudiante' LIMIT 1), 'Mateo Ruiz', 'mateo.ruiz@eduvision.local', 'mateo.ruiz', SHA2('estudiante123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'estudiante' LIMIT 1), 'Camila Soto', 'camila.soto@eduvision.local', 'camila.soto', SHA2('estudiante123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'estudiante' LIMIT 1), 'Daniel Paredes', 'daniel.paredes@eduvision.local', 'daniel.paredes', SHA2('estudiante123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'padre de familia' LIMIT 1), 'Maria Herrera', 'maria.herrera@eduvision.local', 'maria.herrera', SHA2('padre123', 256), 1),
    ((SELECT id FROM roles WHERE name = 'padre de familia' LIMIT 1), 'Jose Soto', 'jose.soto@eduvision.local', 'jose.soto', SHA2('padre123', 256), 1);

INSERT INTO estudiantes (user_id, student_code, grade_level, group_name, guardian_name, guardian_email)
VALUES
    ((SELECT id FROM usuarios WHERE username = 'lucia.herrera'), 'EST-1001', '10A', 'A', 'Maria Herrera', 'maria.herrera@eduvision.local'),
    ((SELECT id FROM usuarios WHERE username = 'mateo.ruiz'), 'EST-1002', '9B', 'B', 'Jose Ruiz', 'jose.ruiz@eduvision.local'),
    ((SELECT id FROM usuarios WHERE username = 'camila.soto'), 'EST-1003', '11A', 'A', 'Jose Soto', 'jose.soto@eduvision.local'),
    ((SELECT id FROM usuarios WHERE username = 'daniel.paredes'), 'EST-1004', '8C', 'C', 'Laura Paredes', 'laura.paredes@eduvision.local');

INSERT INTO docentes (user_id, employee_code, specialty)
VALUES
    ((SELECT id FROM usuarios WHERE username = 'sofia.mendoza'), 'DOC-2001', 'Matematicas'),
    ((SELECT id FROM usuarios WHERE username = 'carlos.mejia'), 'DOC-2002', 'Lengua'),
    ((SELECT id FROM usuarios WHERE username = 'ana.torres'), 'DOC-2003', 'Ciencias');

INSERT INTO materias (name, code, credits)
VALUES
    ('Matematicas', 'MAT-01', 4),
    ('Lengua', 'LEN-01', 3),
    ('Ciencias', 'CIE-01', 4),
    ('Historia', 'HIS-01', 2),
    ('Ingles', 'ING-01', 3);

INSERT INTO evaluaciones (subject_id, teacher_id, title, period, weight, scheduled_at)
VALUES
    ((SELECT id FROM materias WHERE code = 'MAT-01'), (SELECT id FROM docentes WHERE employee_code = 'DOC-2001'), 'Parcial Matematicas P1', 'Periodo 1', 0.30, NOW()),
    ((SELECT id FROM materias WHERE code = 'LEN-01'), (SELECT id FROM docentes WHERE employee_code = 'DOC-2002'), 'Ensayo Lengua P1', 'Periodo 1', 0.25, NOW()),
    ((SELECT id FROM materias WHERE code = 'CIE-01'), (SELECT id FROM docentes WHERE employee_code = 'DOC-2003'), 'Laboratorio Ciencias P1', 'Periodo 1', 0.35, NOW());

INSERT INTO calificaciones (evaluation_id, student_id, score, feedback)
VALUES
    ((SELECT id FROM evaluaciones WHERE title = 'Parcial Matematicas P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1001'), 9.40, 'Excelente resolucion de problemas.'),
    ((SELECT id FROM evaluaciones WHERE title = 'Parcial Matematicas P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1002'), 7.10, 'Mejorar precision en ejercicios.'),
    ((SELECT id FROM evaluaciones WHERE title = 'Parcial Matematicas P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1003'), 5.90, 'Requiere reforzamiento inmediato.'),
    ((SELECT id FROM evaluaciones WHERE title = 'Parcial Matematicas P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1004'), 8.60, 'Buen dominio general.'),

    ((SELECT id FROM evaluaciones WHERE title = 'Ensayo Lengua P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1001'), 9.10, 'Muy buena argumentacion.'),
    ((SELECT id FROM evaluaciones WHERE title = 'Ensayo Lengua P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1002'), 7.50, 'Buena estructura con mejoras pendientes.'),
    ((SELECT id FROM evaluaciones WHERE title = 'Ensayo Lengua P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1003'), 6.40, 'Debe mejorar coherencia textual.'),
    ((SELECT id FROM evaluaciones WHERE title = 'Ensayo Lengua P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1004'), 8.40, 'Buen desempeno.'),

    ((SELECT id FROM evaluaciones WHERE title = 'Laboratorio Ciencias P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1001'), 9.20, 'Excelente analisis experimental.'),
    ((SELECT id FROM evaluaciones WHERE title = 'Laboratorio Ciencias P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1002'), 6.90, 'Necesita mejorar metodos.'),
    ((SELECT id FROM evaluaciones WHERE title = 'Laboratorio Ciencias P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1003'), 5.80, 'Presenta vacios conceptuales.'),
    ((SELECT id FROM evaluaciones WHERE title = 'Laboratorio Ciencias P1'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1004'), 8.80, 'Muy buena ejecucion.');

INSERT INTO asistencias (student_id, subject_id, status, recorded_at)
VALUES
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1001'), (SELECT id FROM materias WHERE code = 'MAT-01'), 'presente', NOW()),
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1002'), (SELECT id FROM materias WHERE code = 'MAT-01'), 'presente', NOW()),
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1003'), (SELECT id FROM materias WHERE code = 'MAT-01'), 'ausente', NOW()),
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1004'), (SELECT id FROM materias WHERE code = 'MAT-01'), 'presente', NOW()),
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1001'), (SELECT id FROM materias WHERE code = 'CIE-01'), 'presente', NOW()),
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1002'), (SELECT id FROM materias WHERE code = 'CIE-01'), 'tarde', NOW()),
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1003'), (SELECT id FROM materias WHERE code = 'CIE-01'), 'ausente', NOW()),
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1004'), (SELECT id FROM materias WHERE code = 'CIE-01'), 'presente', NOW());

INSERT INTO notificaciones (user_id, title, message, channel, is_read)
VALUES
    ((SELECT id FROM usuarios WHERE username = 'maria.herrera'), 'Nueva calificacion registrada', 'Matematicas actualizo el examen parcial de 10A.', 'dashboard', 0),
    ((SELECT id FROM usuarios WHERE username = 'coordinador.academico'), 'Alerta de bajo rendimiento', 'Camila Soto descendio por debajo del umbral esperado.', 'email', 0),
    ((SELECT id FROM usuarios WHERE username = 'ana.torres'), 'Ausencias detectadas', 'Mateo Ruiz acumula inasistencias en Ciencias.', 'system', 0);

INSERT INTO reconocimiento_facial (user_id, encoding_hash, provider)
VALUES
    ((SELECT id FROM usuarios WHERE username = 'coordinador.academico'), SHA2('face-embedding-coordinador-demo', 256), 'FaceNet'),
    ((SELECT id FROM usuarios WHERE username = 'sofia.mendoza'), SHA2('face-embedding-sofia-demo', 256), 'FaceNet');

INSERT INTO parent_student_links (parent_user_id, student_id, relationship)
VALUES
    ((SELECT id FROM usuarios WHERE username = 'maria.herrera'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1001'), 'madre'),
    ((SELECT id FROM usuarios WHERE username = 'jose.soto'), (SELECT id FROM estudiantes WHERE student_code = 'EST-1003'), 'padre');

INSERT INTO teacher_feedback (student_id, teacher_id, teaching_quality, clarity, support_level, organization_level, motivation_level, overall_score, comment)
VALUES
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1001'), (SELECT id FROM docentes WHERE employee_code = 'DOC-2001'), 9, 9, 8, 9, 9, 8.80, 'Explica con mucha claridad y motiva al grupo.'),
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1002'), (SELECT id FROM docentes WHERE employee_code = 'DOC-2002'), 8, 8, 8, 7, 8, 7.80, 'Buen manejo del curso, puede mejorar dinamica de clase.'),
    ((SELECT id FROM estudiantes WHERE student_code = 'EST-1003'), (SELECT id FROM docentes WHERE employee_code = 'DOC-2003'), 9, 8, 9, 8, 9, 8.60, 'Atiende dudas y promueve aprendizaje activo.');

INSERT INTO chat_messages (from_user_id, to_user_id, message, is_read)
VALUES
    ((SELECT id FROM usuarios WHERE username = 'lucia.herrera'), (SELECT id FROM usuarios WHERE username = 'sofia.mendoza'), 'Profe, podria explicarme nuevamente el tema de ecuaciones?', 0),
    ((SELECT id FROM usuarios WHERE username = 'sofia.mendoza'), (SELECT id FROM usuarios WHERE username = 'lucia.herrera'), 'Claro, revisemos manana al inicio de clase.', 0),
    ((SELECT id FROM usuarios WHERE username = 'maria.herrera'), (SELECT id FROM usuarios WHERE username = 'carlos.mejia'), 'Buenas tardes, quisiera conocer el progreso de Lucia en Lengua.', 0);

INSERT INTO system_settings (setting_key, setting_value)
VALUES
    ('institution_name', 'Escuela Innovacion Digital'),
    ('institution_email', 'contacto@eduvision.local'),
    ('institution_phone', '+57 300 000 0000'),
    ('evaluation_scale', '0-10'),
    ('passing_score', '7.0'),
    ('notifications_enabled', 'true'),
    ('face_threshold', '0.62'),
    ('active_period', 'Periodo 1');

INSERT INTO academic_periods (period_name, start_date, end_date, is_active)
VALUES
    ('Periodo 1', '2026-01-15', '2026-05-30', 1),
    ('Periodo 2', '2026-06-15', '2026-10-30', 0);

INSERT INTO notification_rules (role_id, channel, event_key, is_enabled)
VALUES
    ((SELECT id FROM roles WHERE name = 'estudiante'), 'dashboard', 'nueva_calificacion', 1),
    ((SELECT id FROM roles WHERE name = 'padre de familia'), 'email', 'alerta_bajo_rendimiento', 1),
    ((SELECT id FROM roles WHERE name = 'docente'), 'dashboard', 'nuevo_mensaje', 1);

INSERT INTO subject_evaluation_params (subject_id, min_passing_score, warning_threshold, weight_exam, weight_tasks, weight_project)
VALUES
    ((SELECT id FROM materias WHERE code = 'MAT-01'), 7.00, 6.20, 0.55, 0.25, 0.20),
    ((SELECT id FROM materias WHERE code = 'LEN-01'), 7.00, 6.00, 0.40, 0.35, 0.25),
    ((SELECT id FROM materias WHERE code = 'CIE-01'), 7.00, 6.10, 0.50, 0.30, 0.20);

INSERT INTO settings_audit_log (actor_username, action_key, target_key, details)
VALUES
    ('admin', 'settings.bootstrap', 'institution_name', 'Configuracion inicial cargada desde seed'),
    ('admin', 'periods.bootstrap', 'Periodo 1', 'Periodo activo inicial configurado');
