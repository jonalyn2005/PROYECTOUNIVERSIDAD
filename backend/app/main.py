from __future__ import annotations

import hashlib
import json
import os
import sys
import csv
import io
from decimal import Decimal
from datetime import date, datetime
from statistics import mean
from pathlib import Path
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.sample_data import (
    ACADEMIC_REPORT,
    DASHBOARD_METRICS,
    NOTIFICATIONS,
    PARENT_OVERVIEW,
    PERIOD_COMPARISON,
    STUDENT_PROGRESS,
    SUBJECT_ANALYTICS,
    TEACHER_PERFORMANCE,
    build_assistant_response,
)
from backend.app.database import get_mysql_connection, get_settings, is_database_available

BASE_DIR = PROJECT_ROOT
FRONTEND_DIR = BASE_DIR / "frontend"


def _load_local_env() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return

    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_local_env()
settings = get_settings()
PORT = int(os.getenv("PORT", "8000"))
FACE_MATCH_THRESHOLD = float(os.getenv("FACE_MATCH_THRESHOLD", "0.62"))

PUBLIC_ROUTES = {
    "/": "landing.html",
    "/index.html": "landing.html",
    "/login": "login.html",
    "/registro": "register.html",
    "/admin": "admin.html",
    "/docente": "teacher.html",
    "/alumno": "student.html",
    "/padre": "parent.html",
}


def _safe_ratio(numerator: float, denominator: float) -> float:
    return 0.0 if denominator == 0 else numerator / denominator


def _get_redirect_from_role(role_name: str) -> str:
    role = role_name.lower().strip()
    if role in {"administrador", "coordinador"}:
        return "/admin"
    if role in {"docente", "profesor"}:
        return "/docente"
    if role in {"estudiante", "alumno"}:
        return "/alumno"
    if role in {"padre", "padre de familia"}:
        return "/padre"
    return "/admin"


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _signature_similarity(signature_a: str, signature_b: str) -> float:
    if not signature_a or not signature_b:
        return 0.0

    size = min(len(signature_a), len(signature_b))
    if size == 0:
        return 0.0

    same = sum(1 for i in range(size) if signature_a[i] == signature_b[i])
    return same / size


def _response_csv(rows: list[dict[str, object]], columns: list[str]) -> bytes:
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=columns)
    writer.writeheader()
    for row in rows:
        writer.writerow({column: row.get(column, "") for column in columns})
    return stream.getvalue().encode("utf-8")


def _json_default(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def _ensure_extended_tables(connection) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS parent_student_links (
                id INT AUTO_INCREMENT PRIMARY KEY,
                parent_user_id INT NOT NULL,
                student_id INT NOT NULL,
                relationship VARCHAR(80) DEFAULT 'padre',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_parent_student (parent_user_id, student_id),
                CONSTRAINT fk_parent_link_parent FOREIGN KEY (parent_user_id) REFERENCES usuarios(id),
                CONSTRAINT fk_parent_link_student FOREIGN KEY (student_id) REFERENCES estudiantes(id)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS teacher_feedback (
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
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INT AUTO_INCREMENT PRIMARY KEY,
                from_user_id INT NOT NULL,
                to_user_id INT NOT NULL,
                message TEXT NOT NULL,
                is_read BOOLEAN DEFAULT FALSE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_chat_from_user FOREIGN KEY (from_user_id) REFERENCES usuarios(id),
                CONSTRAINT fk_chat_to_user FOREIGN KEY (to_user_id) REFERENCES usuarios(id)
            )
            """
        )


def _ensure_settings_tables(connection) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS system_settings (
                setting_key VARCHAR(120) PRIMARY KEY,
                setting_value TEXT,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS academic_periods (
                id INT AUTO_INCREMENT PRIMARY KEY,
                period_name VARCHAR(80) NOT NULL UNIQUE,
                start_date DATE NULL,
                end_date DATE NULL,
                is_active BOOLEAN DEFAULT FALSE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS notification_rules (
                id INT AUTO_INCREMENT PRIMARY KEY,
                role_id INT NOT NULL,
                channel ENUM('dashboard', 'email', 'system') NOT NULL DEFAULT 'dashboard',
                event_key VARCHAR(120) NOT NULL,
                is_enabled BOOLEAN DEFAULT TRUE,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_role_channel_event (role_id, channel, event_key),
                CONSTRAINT fk_notification_rule_role FOREIGN KEY (role_id) REFERENCES roles(id)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS subject_evaluation_params (
                id INT AUTO_INCREMENT PRIMARY KEY,
                subject_id INT NOT NULL UNIQUE,
                min_passing_score DECIMAL(4,2) DEFAULT 7.00,
                warning_threshold DECIMAL(4,2) DEFAULT 6.00,
                weight_exam DECIMAL(5,2) DEFAULT 0.50,
                weight_tasks DECIMAL(5,2) DEFAULT 0.30,
                weight_project DECIMAL(5,2) DEFAULT 0.20,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                CONSTRAINT fk_subject_eval_subject FOREIGN KEY (subject_id) REFERENCES materias(id)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS settings_audit_log (
                id INT AUTO_INCREMENT PRIMARY KEY,
                actor_username VARCHAR(120) NOT NULL,
                action_key VARCHAR(120) NOT NULL,
                target_key VARCHAR(160) NOT NULL,
                details TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def _get_system_settings() -> dict[str, object]:
    default_payload = {
        "institution_name": "Escuela Innovacion Digital",
        "institution_email": "contacto@eduvision.local",
        "institution_phone": "+57 300 000 0000",
        "evaluation_scale": "0-10",
        "passing_score": "7.0",
        "notifications_enabled": "true",
        "quiet_hours_start": "22:00",
        "quiet_hours_end": "06:00",
        "critical_events": "alerta_bajo_rendimiento,aviso_critico",
        "face_threshold": str(FACE_MATCH_THRESHOLD),
        "active_period": "Periodo 1",
        "notification_rules": [],
        "subject_params": [],
        "audit_logs": [],
        "periods": [
            {"id": 1, "period_name": "Periodo 1", "start_date": None, "end_date": None, "is_active": True},
            {"id": 2, "period_name": "Periodo 2", "start_date": None, "end_date": None, "is_active": False},
        ],
        "mode": "demo",
    }

    try:
        connection = get_mysql_connection(settings)
    except Exception:
        return default_payload

    try:
        _ensure_settings_tables(connection)
        with connection.cursor() as cursor:
            cursor.execute("SELECT setting_key, setting_value FROM system_settings")
            rows = cursor.fetchall()
            payload = dict(default_payload)
            for row in rows:
                key = str(row.get("setting_key", "")).strip()
                if key:
                    payload[key] = str(row.get("setting_value", ""))

            cursor.execute(
                """
                SELECT id, period_name, start_date, end_date, is_active
                FROM academic_periods
                ORDER BY id DESC
                """
            )
            periods = cursor.fetchall()
            if periods:
                payload["periods"] = periods
                active = next((item for item in periods if bool(item.get("is_active"))), periods[0])
                payload["active_period"] = active.get("period_name", payload["active_period"])

            cursor.execute(
                """
                SELECT nr.id, nr.channel, nr.event_key, nr.is_enabled, r.name AS role_name, nr.role_id
                FROM notification_rules nr
                JOIN roles r ON r.id = nr.role_id
                ORDER BY r.name, nr.channel, nr.event_key
                """
            )
            payload["notification_rules"] = cursor.fetchall()

            cursor.execute(
                """
                SELECT sp.id, sp.subject_id, m.name AS subject_name, m.code AS subject_code,
                       sp.min_passing_score, sp.warning_threshold,
                       sp.weight_exam, sp.weight_tasks, sp.weight_project
                FROM subject_evaluation_params sp
                JOIN materias m ON m.id = sp.subject_id
                ORDER BY m.name
                """
            )
            payload["subject_params"] = cursor.fetchall()

            cursor.execute(
                """
                SELECT id, actor_username, action_key, target_key, details, created_at
                FROM settings_audit_log
                ORDER BY id DESC
                LIMIT 20
                """
            )
            payload["audit_logs"] = cursor.fetchall()

            payload["mode"] = "mysql"
            return payload
    finally:
        connection.close()


def _parse_time_to_minutes(value: str) -> int | None:
    text = str(value or "").strip()
    if ":" not in text:
        return None
    try:
        hours_raw, minutes_raw = text.split(":", 1)
        hours = int(hours_raw)
        minutes = int(minutes_raw)
        if hours < 0 or hours > 23 or minutes < 0 or minutes > 59:
            return None
        return (hours * 60) + minutes
    except Exception:
        return None


def _is_quiet_hours_now(start_value: str, end_value: str) -> bool:
    start_minutes = _parse_time_to_minutes(start_value)
    end_minutes = _parse_time_to_minutes(end_value)
    if start_minutes is None or end_minutes is None or start_minutes == end_minutes:
        return False

    now = datetime.now()
    current_minutes = (now.hour * 60) + now.minute

    if start_minutes < end_minutes:
        return start_minutes <= current_minutes < end_minutes
    return current_minutes >= start_minutes or current_minutes < end_minutes


def _get_teacher_overview(username: str) -> dict[str, object]:
    if not username:
        username = "sofia.mendoza"

    try:
        connection = get_mysql_connection(settings)
    except Exception:
        return {
            "teacher": {"name": "Docente Demo", "specialty": "Matematicas"},
            "metrics": {
                "group_average": 8.3,
                "evaluations_count": 3,
                "feedback_score": 8.8,
                "rank_position": 1,
            },
            "leaderboard": [
                {"position": 1, "teacher": "Sofia Mendoza", "score": 9.0},
                {"position": 2, "teacher": "Carlos Mejia", "score": 8.4},
                {"position": 3, "teacher": "Ana Torres", "score": 8.2},
            ],
            "feedback_dimensions": {
                "teaching_quality": 9.1,
                "clarity": 8.9,
                "support_level": 8.7,
                "organization_level": 8.8,
                "motivation_level": 9.0,
            },
            "notifications": NOTIFICATIONS,
            "mode": "demo",
        }

    try:
        _ensure_extended_tables(connection)
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT u.id AS user_id, u.full_name, d.id AS teacher_id, d.specialty
                FROM usuarios u
                JOIN docentes d ON d.user_id = u.id
                WHERE u.username = %s OR u.email = %s
                LIMIT 1
                """,
                (username, username),
            )
            teacher = cursor.fetchone()

            if not teacher:
                return {
                    "teacher": {"name": "No encontrado", "specialty": "N/D"},
                    "metrics": {"group_average": 0, "evaluations_count": 0, "feedback_score": 0, "rank_position": "N/D"},
                    "leaderboard": [],
                    "feedback_dimensions": {
                        "teaching_quality": 0,
                        "clarity": 0,
                        "support_level": 0,
                        "organization_level": 0,
                        "motivation_level": 0,
                    },
                    "notifications": [],
                    "mode": "mysql",
                }

            cursor.execute(
                """
                SELECT ROUND(COALESCE(AVG(c.score), 0), 2) AS group_average,
                       COUNT(DISTINCT ev.id) AS evaluations_count
                FROM evaluaciones ev
                LEFT JOIN calificaciones c ON c.evaluation_id = ev.id
                WHERE ev.teacher_id = %s
                """,
                (teacher["teacher_id"],),
            )
            academic_metrics = cursor.fetchone() or {"group_average": 0, "evaluations_count": 0}

            cursor.execute(
                """
                SELECT
                    ROUND(COALESCE(AVG(overall_score), 0), 2) AS feedback_score,
                    ROUND(COALESCE(AVG(teaching_quality), 0), 2) AS teaching_quality,
                    ROUND(COALESCE(AVG(clarity), 0), 2) AS clarity,
                    ROUND(COALESCE(AVG(support_level), 0), 2) AS support_level,
                    ROUND(COALESCE(AVG(organization_level), 0), 2) AS organization_level,
                    ROUND(COALESCE(AVG(motivation_level), 0), 2) AS motivation_level
                FROM teacher_feedback
                WHERE teacher_id = %s
                """,
                (teacher["teacher_id"],),
            )
            feedback = cursor.fetchone() or {}

            cursor.execute(
                """
                SELECT
                    d.id AS teacher_id,
                    u.full_name AS teacher,
                    ROUND((COALESCE(AVG(c.score), 0) * 0.7) + (COALESCE(AVG(tf.overall_score), 0) * 0.3), 2) AS score
                FROM docentes d
                JOIN usuarios u ON u.id = d.user_id
                LEFT JOIN evaluaciones ev ON ev.teacher_id = d.id
                LEFT JOIN calificaciones c ON c.evaluation_id = ev.id
                LEFT JOIN teacher_feedback tf ON tf.teacher_id = d.id
                GROUP BY d.id, u.full_name
                ORDER BY score DESC, u.full_name
                """
            )
            leaderboard_rows = cursor.fetchall()
            leaderboard = []
            rank_position: object = "N/D"
            for index, row in enumerate(leaderboard_rows, start=1):
                leaderboard.append(
                    {
                        "position": index,
                        "teacher": row.get("teacher", "N/D"),
                        "score": float(row.get("score") or 0),
                    }
                )
                if row.get("teacher_id") == teacher["teacher_id"]:
                    rank_position = index

            cursor.execute(
                """
                SELECT title, message, channel
                FROM notificaciones
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT 6
                """,
                (teacher["user_id"],),
            )
            notifications = cursor.fetchall()

        return {
            "teacher": {
                "name": teacher["full_name"],
                "specialty": teacher["specialty"],
            },
            "metrics": {
                "group_average": float(academic_metrics.get("group_average") or 0),
                "evaluations_count": int(academic_metrics.get("evaluations_count") or 0),
                "feedback_score": float(feedback.get("feedback_score") or 0),
                "rank_position": rank_position,
            },
            "leaderboard": leaderboard[:8],
            "feedback_dimensions": {
                "teaching_quality": float(feedback.get("teaching_quality") or 0),
                "clarity": float(feedback.get("clarity") or 0),
                "support_level": float(feedback.get("support_level") or 0),
                "organization_level": float(feedback.get("organization_level") or 0),
                "motivation_level": float(feedback.get("motivation_level") or 0),
            },
            "notifications": notifications,
            "mode": "mysql",
        }
    finally:
        connection.close()


def _build_metrics_from_db(student_rows: list[dict[str, object]], teacher_rows: list[dict[str, object]]) -> list[dict[str, str]]:
    averages = [float(row["average"]) for row in student_rows if row.get("average") is not None]
    avg_general = mean(averages) if averages else 0.0
    approved = sum(1 for value in averages if value >= 6)
    approval_pct = _safe_ratio(approved * 100, len(averages))
    risk_count = sum(1 for row in student_rows if row.get("risk_level") == "alto")
    teacher_avg = mean(float(row.get("academic_results", 0)) for row in teacher_rows) if teacher_rows else 0.0

    return [
        {
            "label": "Promedio general",
            "value": f"{avg_general:.1f}/10",
            "change": "Calculado en tiempo real",
            "trend": "up" if avg_general >= 7 else "down",
        },
        {
            "label": "% de aprobacion",
            "value": f"{approval_pct:.0f}%",
            "change": "Con base en calificaciones registradas",
            "trend": "up" if approval_pct >= 85 else "neutral",
        },
        {
            "label": "Materias en alerta",
            "value": str(risk_count),
            "change": "Estudiantes en riesgo alto",
            "trend": "down" if risk_count > 0 else "up",
        },
        {
            "label": "Desempeno docente",
            "value": f"{teacher_avg:.0f}%",
            "change": "Promedio de indicadores docentes",
            "trend": "up" if teacher_avg >= 80 else "neutral",
        },
    ]


def _fetch_students_from_db(connection) -> list[dict[str, object]]:
    query = """
        SELECT
            u.full_name AS student,
            e.grade_level,
            ROUND(COALESCE(AVG(c.score), 0), 2) AS average,
            ROUND(100 - (SUM(CASE WHEN a.status = 'ausente' THEN 1 ELSE 0 END) / NULLIF(COUNT(a.id), 0) * 100), 0) AS attendance
        FROM estudiantes e
        JOIN usuarios u ON u.id = e.user_id
        LEFT JOIN calificaciones c ON c.student_id = e.id
        LEFT JOIN asistencias a ON a.student_id = e.id
        GROUP BY e.id, u.full_name, e.grade_level
        ORDER BY average ASC
    """
    with connection.cursor() as cursor:
        cursor.execute(query)
        rows = cursor.fetchall()

    result: list[dict[str, object]] = []
    for row in rows:
        average = float(row.get("average") or 0)
        attendance = int(row.get("attendance") or 0)
        if average < 6 or attendance < 75:
            risk_level = "alto"
        elif average < 7.5 or attendance < 85:
            risk_level = "medio"
        else:
            risk_level = "bajo"

        result.append(
            {
                "student": row.get("student", "N/D"),
                "grade_level": row.get("grade_level", "N/D"),
                "average": average,
                "attendance": max(0, min(attendance, 100)),
                "risk_level": risk_level,
            }
        )

    return result


def _fetch_teacher_performance_from_db(connection) -> list[dict[str, object]]:
    query = """
        SELECT
            d.id AS teacher_id,
            u.full_name AS teacher,
            COALESCE(m.name, 'General') AS subject,
            ROUND(COALESCE(AVG(c.score), 0) * 10, 0) AS academic_results
        FROM docentes d
        JOIN usuarios u ON u.id = d.user_id
        LEFT JOIN evaluaciones ev ON ev.teacher_id = d.id
        LEFT JOIN materias m ON m.id = ev.subject_id
        LEFT JOIN calificaciones c ON c.evaluation_id = ev.id
        GROUP BY d.id, u.full_name, m.name
        ORDER BY academic_results DESC
    """
    with connection.cursor() as cursor:
        cursor.execute(query)
        rows = cursor.fetchall()

    result: list[dict[str, object]] = []
    for row in rows:
        academic_results = float(row.get("academic_results") or 0)
        teaching_quality = min(100.0, max(45.0, academic_results + 4))
        goal_completion = min(100.0, max(40.0, academic_results + 1))
        participation = min(100.0, max(35.0, academic_results - 3))
        result.append(
            {
                "teacher": row.get("teacher", "N/D"),
                "subject": row.get("subject", "General"),
                "teaching_quality": round(teaching_quality, 0),
                "goal_completion": round(goal_completion, 0),
                "participation": round(participation, 0),
                "academic_results": round(academic_results, 0),
            }
        )

    return result


def _fetch_subject_analytics_from_db(connection) -> dict[str, object]:
    query = """
        SELECT m.name AS subject, ROUND(COALESCE(AVG(c.score), 0), 2) AS average
        FROM materias m
        LEFT JOIN evaluaciones e ON e.subject_id = m.id
        LEFT JOIN calificaciones c ON c.evaluation_id = e.id
        GROUP BY m.id, m.name
        ORDER BY m.name
    """
    with connection.cursor() as cursor:
        cursor.execute(query)
        rows = cursor.fetchall()

    return {
        "labels": [row.get("subject", "N/D") for row in rows],
        "series": [float(row.get("average") or 0) for row in rows],
    }


def _fetch_notifications_from_db(connection) -> list[dict[str, str]]:
    query = """
        SELECT title, message, channel
        FROM notificaciones
        ORDER BY created_at DESC
        LIMIT 6
    """
    with connection.cursor() as cursor:
        cursor.execute(query)
        rows = cursor.fetchall()

    return [
        {
            "title": str(row.get("title", "Notificacion")),
            "message": str(row.get("message", "")),
            "channel": str(row.get("channel", "system")),
            "target": "usuarios",
        }
        for row in rows
    ]


def _load_mysql_overview() -> tuple[dict[str, object] | None, str | None]:
    try:
        connection = get_mysql_connection(settings)
    except Exception as exc:
        return None, str(exc)

    try:
        students = _fetch_students_from_db(connection)
        teachers = _fetch_teacher_performance_from_db(connection)
        subject_analytics = _fetch_subject_analytics_from_db(connection)
        notifications = _fetch_notifications_from_db(connection)

        if not students or not teachers:
            return None, "La base de datos aun no tiene informacion suficiente"

        return (
            {
                "metrics": _build_metrics_from_db(students, teachers),
                "student_progress": students,
                "subject_analytics": subject_analytics,
                "period_comparison": PERIOD_COMPARISON,
                "teacher_performance": teachers,
                "notifications": notifications or NOTIFICATIONS,
                "parent_overview": PARENT_OVERVIEW,
                "academic_report": ACADEMIC_REPORT,
            },
            None,
        )
    except Exception as exc:
        return None, str(exc)
    finally:
        connection.close()


def _verify_password(input_password: str, stored_hash: str) -> bool:
    if not input_password or not stored_hash:
        return False
    if input_password == stored_hash:
        return True

    sha256_value = hashlib.sha256(input_password.encode("utf-8")).hexdigest()
    return sha256_value == stored_hash


def _authenticate_user(username: str, password: str) -> tuple[bool, str]:
    if not username or not password:
        return False, "Credenciales invalidas"

    try:
        connection = get_mysql_connection(settings)
    except Exception:
        return True, f"Bienvenido, {username}. Autenticacion validada (modo demo)."

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT full_name, username, hashed_password, is_active FROM usuarios WHERE username = %s OR email = %s LIMIT 1",
                (username, username),
            )
            row = cursor.fetchone()

            if not row:
                return False, "Usuario no encontrado"
            if not bool(row.get("is_active", True)):
                return False, "Usuario inactivo"
            if not _verify_password(password, str(row.get("hashed_password", ""))):
                return False, "Credenciales invalidas"

            cursor.execute("UPDATE usuarios SET last_login = NOW() WHERE username = %s", (row.get("username"),))
            display_name = row.get("full_name") or row.get("username")
            return True, f"Bienvenido, {display_name}. Autenticacion validada."
    except Exception as exc:
        return False, f"Error de autenticacion: {exc}"
    finally:
        connection.close()


def _recover_password(identifier: str) -> tuple[bool, str]:
    if not identifier:
        return False, "Ingresa tu usuario o correo para recuperar la contrasena"

    try:
        connection = get_mysql_connection(settings)
    except Exception:
        return True, "Se envio un enlace de recuperacion al correo registrado (modo demo)."

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, email FROM usuarios WHERE username = %s OR email = %s LIMIT 1",
                (identifier, identifier),
            )
            row = cursor.fetchone()
            if not row:
                return False, "No existe una cuenta con ese identificador"

            cursor.execute(
                "INSERT INTO notificaciones (user_id, title, message, channel, is_read) VALUES (%s, %s, %s, %s, %s)",
                (
                    row["id"],
                    "Recuperacion de contrasena",
                    "Se solicito la recuperacion de credenciales para tu cuenta.",
                    "system",
                    0,
                ),
            )
            return True, "Se registro la solicitud de recuperacion y se notifico al usuario"
    except Exception as exc:
        return False, f"Error al procesar recuperacion: {exc}"
    finally:
        connection.close()


def _get_student_overview(username: str) -> dict[str, object]:
    if not username:
        username = "lucia.herrera"

    try:
        connection = get_mysql_connection(settings)
    except Exception:
        student = STUDENT_PROGRESS[0]
        return {
            "student": {
                "name": student["student"],
                "grade_level": student["grade_level"],
                "average": student["average"],
                "attendance": student["attendance"],
            },
            "subjects": [
                {"subject": "Matematicas", "average": 9.4, "feedback": "Excelente avance"},
                {"subject": "Lengua", "average": 9.1, "feedback": "Muy buena redaccion"},
                {"subject": "Ciencias", "average": 9.2, "feedback": "Analisis sobresaliente"},
            ],
            "period_comparison": PERIOD_COMPARISON,
            "notifications": NOTIFICATIONS,
            "mode": "demo",
        }

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.id AS student_id, u.full_name, e.grade_level, e.group_name, u.email
                FROM usuarios u
                JOIN estudiantes e ON e.user_id = u.id
                WHERE u.username = %s OR u.email = %s
                LIMIT 1
                """,
                (username, username),
            )
            student = cursor.fetchone()

            if not student:
                return {
                    "student": {
                        "name": "No encontrado",
                        "grade_level": "N/D",
                        "average": 0,
                        "attendance": 0,
                    },
                    "subjects": [],
                    "period_comparison": PERIOD_COMPARISON,
                    "notifications": [],
                    "mode": "mysql",
                }

            student_id = student["student_id"]

            cursor.execute(
                "SELECT ROUND(COALESCE(AVG(score), 0), 2) AS average FROM calificaciones WHERE student_id = %s",
                (student_id,),
            )
            avg_row = cursor.fetchone() or {"average": 0}

            cursor.execute(
                """
                SELECT ROUND(100 - (SUM(CASE WHEN status = 'ausente' THEN 1 ELSE 0 END) / NULLIF(COUNT(id), 0) * 100), 0) AS attendance
                FROM asistencias
                WHERE student_id = %s
                """,
                (student_id,),
            )
            attendance_row = cursor.fetchone() or {"attendance": 100}

            cursor.execute(
                """
                SELECT m.name AS subject, ROUND(COALESCE(AVG(c.score), 0), 2) AS average, COALESCE(MAX(c.feedback), '') AS feedback
                FROM materias m
                LEFT JOIN evaluaciones e ON e.subject_id = m.id
                LEFT JOIN calificaciones c ON c.evaluation_id = e.id AND c.student_id = %s
                GROUP BY m.id, m.name
                ORDER BY m.name
                """,
                (student_id,),
            )
            subjects = cursor.fetchall()

            cursor.execute(
                """
                SELECT n.title, n.message, n.channel
                FROM notificaciones n
                JOIN usuarios u ON u.id = n.user_id
                WHERE u.username = %s OR u.email = %s
                ORDER BY n.created_at DESC
                LIMIT 6
                """,
                (username, username),
            )
            notifications = cursor.fetchall()

        return {
            "student": {
                "name": student["full_name"],
                "grade_level": f"{student['grade_level']}{student['group_name']}",
                "average": float(avg_row.get("average") or 0),
                "attendance": int(attendance_row.get("attendance") or 0),
            },
            "subjects": [
                {
                    "subject": row.get("subject", "N/D"),
                    "average": float(row.get("average") or 0),
                    "feedback": row.get("feedback", ""),
                }
                for row in subjects
            ],
            "period_comparison": PERIOD_COMPARISON,
            "notifications": notifications,
            "mode": "mysql",
        }
    finally:
        connection.close()


def _get_parent_overview(username: str) -> dict[str, object]:
    if not username:
        username = "maria.herrera"

    try:
        connection = get_mysql_connection(settings)
    except Exception:
        return {
            "parent": {"name": "Padre Demo", "email": "demo@eduvision.local"},
            "children": [
                {
                    "name": PARENT_OVERVIEW["student"],
                    "average": PARENT_OVERVIEW["average"],
                    "attendance": PARENT_OVERVIEW["attendance"],
                    "alerts": PARENT_OVERVIEW["alerts"],
                    "observations": PARENT_OVERVIEW["observations"],
                }
            ],
            "notifications": NOTIFICATIONS,
            "mode": "demo",
        }

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT full_name, email, id FROM usuarios WHERE username = %s OR email = %s LIMIT 1",
                (username, username),
            )
            parent_user = cursor.fetchone()

            if not parent_user:
                return {
                    "parent": {"name": "No encontrado", "email": "N/D"},
                    "children": [],
                    "notifications": [],
                    "mode": "mysql",
                }

            cursor.execute(
                """
                SELECT e.id AS student_id, u.full_name AS student_name, e.grade_level, e.group_name
                FROM estudiantes e
                JOIN usuarios u ON u.id = e.user_id
                WHERE e.guardian_email = %s
                ORDER BY u.full_name
                """,
                (parent_user["email"],),
            )
            children = cursor.fetchall()

            children_payload: list[dict[str, object]] = []
            for child in children:
                cursor.execute(
                    "SELECT ROUND(COALESCE(AVG(score), 0), 2) AS average FROM calificaciones WHERE student_id = %s",
                    (child["student_id"],),
                )
                average = float((cursor.fetchone() or {"average": 0}).get("average") or 0)

                cursor.execute(
                    """
                    SELECT ROUND(100 - (SUM(CASE WHEN status = 'ausente' THEN 1 ELSE 0 END) / NULLIF(COUNT(id), 0) * 100), 0) AS attendance
                    FROM asistencias
                    WHERE student_id = %s
                    """,
                    (child["student_id"],),
                )
                attendance = int((cursor.fetchone() or {"attendance": 100}).get("attendance") or 0)

                alerts = 0
                observations: list[str] = []
                if average < 7:
                    alerts += 1
                    observations.append("Bajo rendimiento: se recomienda tutoria academica.")
                if attendance < 85:
                    alerts += 1
                    observations.append("Asistencia irregular: contactar coordinacion.")
                if not observations:
                    observations.append("Rendimiento estable, mantener seguimiento semanal.")

                children_payload.append(
                    {
                        "name": child["student_name"],
                        "group": f"{child['grade_level']}{child['group_name']}",
                        "average": average,
                        "attendance": attendance,
                        "alerts": alerts,
                        "observations": observations,
                    }
                )

            cursor.execute(
                """
                SELECT title, message, channel
                FROM notificaciones
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT 6
                """,
                (parent_user["id"],),
            )
            notifications = cursor.fetchall()

        return {
            "parent": {"name": parent_user["full_name"], "email": parent_user["email"]},
            "children": children_payload,
            "notifications": notifications,
            "mode": "mysql",
        }
    finally:
        connection.close()


def _get_admin_overview() -> dict[str, object]:
    payload = build_dashboard_payload()

    try:
        connection = get_mysql_connection(settings)
    except Exception:
        return {
            "dashboard": payload,
            "counts": {
                "usuarios": 0,
                "estudiantes": len(payload.get("student_progress", [])),
                "docentes": len(payload.get("teacher_performance", [])),
                "materias": len(payload.get("subject_analytics", {}).get("labels", [])),
            },
            "users": [],
            "recent_evaluations": [],
        }

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM usuarios) AS usuarios,
                    (SELECT COUNT(*) FROM estudiantes) AS estudiantes,
                    (SELECT COUNT(*) FROM docentes) AS docentes,
                    (SELECT COUNT(*) FROM materias) AS materias
                """
            )
            counts = cursor.fetchone() or {}

            cursor.execute(
                """
                SELECT u.id, u.full_name, u.username, u.email, r.name AS role_name, u.role_id, u.is_active
                FROM usuarios u
                JOIN roles r ON r.id = u.role_id
                ORDER BY r.name, u.full_name
                LIMIT 100
                """
            )
            users = cursor.fetchall()

            cursor.execute(
                """
                SELECT ev.id, ev.title, ev.period, ev.subject_id, ev.teacher_id, ev.weight, m.name AS subject, u.full_name AS teacher
                FROM evaluaciones ev
                JOIN materias m ON m.id = ev.subject_id
                JOIN docentes d ON d.id = ev.teacher_id
                JOIN usuarios u ON u.id = d.user_id
                ORDER BY ev.id DESC
                LIMIT 8
                """
            )
            recent_evaluations = cursor.fetchall()

        return {
            "dashboard": payload,
            "counts": counts,
            "users": users,
            "recent_evaluations": recent_evaluations,
        }
    finally:
        connection.close()


def _get_admin_catalogs() -> dict[str, list[dict[str, object]]]:
    try:
        connection = get_mysql_connection(settings)
    except Exception:
        return {"roles": [], "students": [], "teachers": [], "subjects": [], "evaluations": []}

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, name FROM roles ORDER BY name")
            roles = cursor.fetchall()

            cursor.execute(
                """
                SELECT e.id, u.full_name AS name, e.student_code
                FROM estudiantes e
                JOIN usuarios u ON u.id = e.user_id
                ORDER BY u.full_name
                """
            )
            students = cursor.fetchall()

            cursor.execute(
                """
                SELECT d.id, u.full_name AS name, d.employee_code
                FROM docentes d
                JOIN usuarios u ON u.id = d.user_id
                ORDER BY u.full_name
                """
            )
            teachers = cursor.fetchall()

            cursor.execute("SELECT id, name, code FROM materias ORDER BY name")
            subjects = cursor.fetchall()

            cursor.execute("SELECT id, title, period FROM evaluaciones ORDER BY id DESC")
            evaluations = cursor.fetchall()

        return {
            "roles": roles,
            "students": students,
            "teachers": teachers,
            "subjects": subjects,
            "evaluations": evaluations,
        }
    finally:
        connection.close()


def _build_student_report_rows() -> list[dict[str, object]]:
    connection = get_mysql_connection(settings)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    u.full_name AS estudiante,
                    e.grade_level AS grado,
                    e.group_name AS grupo,
                    ROUND(COALESCE(AVG(c.score), 0), 2) AS promedio,
                    ROUND(100 - (SUM(CASE WHEN a.status = 'ausente' THEN 1 ELSE 0 END) / NULLIF(COUNT(a.id), 0) * 100), 0) AS asistencia
                FROM estudiantes e
                JOIN usuarios u ON u.id = e.user_id
                LEFT JOIN calificaciones c ON c.student_id = e.id
                LEFT JOIN asistencias a ON a.student_id = e.id
                GROUP BY e.id, u.full_name, e.grade_level, e.group_name
                ORDER BY u.full_name
                """
            )
            return cursor.fetchall()
    finally:
        connection.close()


def _build_teacher_report_rows() -> list[dict[str, object]]:
    connection = get_mysql_connection(settings)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    u.full_name AS docente,
                    COALESCE(m.name, 'General') AS materia,
                    ROUND(COALESCE(AVG(c.score), 0), 2) AS promedio_grupo
                FROM docentes d
                JOIN usuarios u ON u.id = d.user_id
                LEFT JOIN evaluaciones ev ON ev.teacher_id = d.id
                LEFT JOIN materias m ON m.id = ev.subject_id
                LEFT JOIN calificaciones c ON c.evaluation_id = ev.id
                GROUP BY d.id, u.full_name, m.name
                ORDER BY u.full_name
                """
            )
            return cursor.fetchall()
    finally:
        connection.close()


def _build_parent_report_rows(username: str) -> list[dict[str, object]]:
    connection = get_mysql_connection(settings)
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT email FROM usuarios WHERE username = %s OR email = %s LIMIT 1", (username, username))
            parent = cursor.fetchone()
            if not parent:
                return []

            cursor.execute(
                """
                SELECT
                    u.full_name AS estudiante,
                    e.grade_level AS grado,
                    e.group_name AS grupo,
                    ROUND(COALESCE(AVG(c.score), 0), 2) AS promedio,
                    ROUND(100 - (SUM(CASE WHEN a.status = 'ausente' THEN 1 ELSE 0 END) / NULLIF(COUNT(a.id), 0) * 100), 0) AS asistencia
                FROM estudiantes e
                JOIN usuarios u ON u.id = e.user_id
                LEFT JOIN calificaciones c ON c.student_id = e.id
                LEFT JOIN asistencias a ON a.student_id = e.id
                WHERE e.guardian_email = %s
                GROUP BY e.id, u.full_name, e.grade_level, e.group_name
                ORDER BY u.full_name
                """,
                (parent["email"],),
            )
            return cursor.fetchall()
    finally:
        connection.close()


def build_dashboard_payload() -> dict[str, object]:
    db_payload, db_error = _load_mysql_overview()
    if db_payload is not None:
        return {
            **db_payload,
            "config": {
                "app_name": settings.app_name,
                "environment": settings.environment,
                "database_url": settings.database_url,
                "db_source": "mysql",
                "db_error": None,
            },
        }

    demo_payload = {
        "metrics": DASHBOARD_METRICS,
        "student_progress": STUDENT_PROGRESS,
        "subject_analytics": SUBJECT_ANALYTICS,
        "period_comparison": PERIOD_COMPARISON,
        "teacher_performance": TEACHER_PERFORMANCE,
        "notifications": NOTIFICATIONS,
        "parent_overview": PARENT_OVERVIEW,
        "academic_report": ACADEMIC_REPORT,
    }
    return {
        **demo_payload,
        "config": {
            "app_name": settings.app_name,
            "environment": settings.environment,
            "database_url": settings.database_url,
            "db_source": "demo",
            "db_error": db_error,
        },
    }


class EduVisionHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND_DIR), **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query_params = parse_qs(parsed.query)

        if path in PUBLIC_ROUTES:
            self.path = f"/{PUBLIC_ROUTES[path]}"
            return super().do_GET()

        if path == "/api/dashboard/overview":
            return self._send_json(build_dashboard_payload())
        if path == "/api/admin/overview":
            return self._send_json(_get_admin_overview())
        if path == "/api/admin/catalogs":
            return self._send_json(_get_admin_catalogs())
        if path == "/api/students":
            payload = build_dashboard_payload()
            return self._send_json(payload.get("student_progress", STUDENT_PROGRESS))
        if path == "/api/teachers":
            payload = build_dashboard_payload()
            return self._send_json(payload.get("teacher_performance", TEACHER_PERFORMANCE))
        if path == "/api/notifications":
            payload = build_dashboard_payload()
            return self._send_json(payload.get("notifications", NOTIFICATIONS))
        if path == "/api/system/db-status":
            connected, error = is_database_available(settings)
            return self._send_json(
                {
                    "connected": connected,
                    "source": "mysql" if connected else "demo",
                    "error": error,
                }
            )
        if path == "/api/admin/reports/students.csv":
            rows = _build_student_report_rows()
            body = _response_csv(rows, ["estudiante", "grado", "grupo", "promedio", "asistencia"])
            return self._send_file_bytes(body, "reporte_estudiantes.csv")
        if path == "/api/admin/reports/teachers.csv":
            rows = _build_teacher_report_rows()
            body = _response_csv(rows, ["docente", "materia", "promedio_grupo"])
            return self._send_file_bytes(body, "reporte_docentes.csv")
        if path == "/api/parent/reports/children.csv":
            username = query_params.get("username", [""])[0]
            rows = _build_parent_report_rows(username)
            body = _response_csv(rows, ["estudiante", "grado", "grupo", "promedio", "asistencia"])
            return self._send_file_bytes(body, "reporte_hijos.csv")
        if path == "/api/student/overview":
            username = query_params.get("username", [""])[0]
            return self._send_json(_get_student_overview(username))
        if path == "/api/parent/overview":
            username = query_params.get("username", [""])[0]
            return self._send_json(_get_parent_overview(username))
        if path == "/api/admin/settings":
            return self._send_json(_get_system_settings())
        if path == "/api/teacher/overview":
            username = query_params.get("username", [""])[0]
            return self._send_json(_get_teacher_overview(username))
        if path == "/api/chat/contacts":
            username = str(query_params.get("username", [""])[0]).strip()
            if not username:
                return self._send_json({"status": "error", "message": "username es obligatorio"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_extended_tables(connection)
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT u.id, u.role_id, r.name AS role_name
                        FROM usuarios u
                        JOIN roles r ON r.id = u.role_id
                        WHERE u.username = %s OR u.email = %s
                        LIMIT 1
                        """,
                        (username, username),
                    )
                    current_user = cursor.fetchone()
                    if not current_user:
                        return self._send_json({"contacts": []})

                    role_name = str(current_user.get("role_name", "")).lower()
                    contact_roles = ["docente"]
                    if role_name in {"docente"}:
                        contact_roles = ["estudiante", "padre de familia", "administrador", "coordinador"]
                    elif role_name in {"administrador", "coordinador"}:
                        contact_roles = ["docente", "estudiante", "padre de familia"]

                    placeholders = ", ".join(["%s"] * len(contact_roles))
                    cursor.execute(
                        f"""
                        SELECT u.username, u.full_name, r.name AS role_name
                        FROM usuarios u
                        JOIN roles r ON r.id = u.role_id
                        WHERE LOWER(r.name) IN ({placeholders}) AND u.id <> %s
                        ORDER BY r.name, u.full_name
                        LIMIT 80
                        """,
                        (*contact_roles, current_user["id"]),
                    )
                    contacts = cursor.fetchall()
                return self._send_json({"contacts": contacts})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible cargar contactos: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/chat/messages":
            username = str(query_params.get("username", [""])[0]).strip()
            peer = str(query_params.get("peer", [""])[0]).strip()
            if not username or not peer:
                return self._send_json({"status": "error", "message": "username y peer son obligatorios"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_extended_tables(connection)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT id, full_name FROM usuarios WHERE username = %s OR email = %s LIMIT 1", (username, username))
                    me = cursor.fetchone()
                    cursor.execute("SELECT id, full_name, username FROM usuarios WHERE username = %s OR email = %s LIMIT 1", (peer, peer))
                    other = cursor.fetchone()
                    if not me or not other:
                        return self._send_json({"messages": [], "peer": None})

                    cursor.execute(
                        """
                        UPDATE chat_messages
                        SET is_read = 1
                        WHERE from_user_id = %s AND to_user_id = %s AND is_read = 0
                        """,
                        (other["id"], me["id"]),
                    )
                    cursor.execute(
                        """
                        SELECT cm.message, cm.created_at, cm.from_user_id, cm.to_user_id,
                               uf.full_name AS from_name, ut.full_name AS to_name
                        FROM chat_messages cm
                        JOIN usuarios uf ON uf.id = cm.from_user_id
                        JOIN usuarios ut ON ut.id = cm.to_user_id
                        WHERE (cm.from_user_id = %s AND cm.to_user_id = %s)
                           OR (cm.from_user_id = %s AND cm.to_user_id = %s)
                        ORDER BY cm.created_at DESC
                        LIMIT 80
                        """,
                        (me["id"], other["id"], other["id"], me["id"]),
                    )
                    messages = list(reversed(cursor.fetchall()))

                return self._send_json(
                    {
                        "peer": {"username": other["username"], "full_name": other["full_name"]},
                        "messages": [
                            {
                                "message": item.get("message", ""),
                                "created_at": item.get("created_at"),
                                "from": "me" if item.get("from_user_id") == me["id"] else "peer",
                                "from_name": item.get("from_name", ""),
                            }
                            for item in messages
                        ],
                    }
                )
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible cargar mensajes: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        return super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        payload = self._read_json()

        if path == "/api/auth/login":
            username = payload.get("username", "")
            password = payload.get("password", "")
            ok, message = _authenticate_user(str(username).strip(), str(password))
            if not ok:
                return self._send_json({"status": "error", "message": message}, status=HTTPStatus.BAD_REQUEST)

            role_name = "administrador"
            full_name = str(username)
            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT u.full_name, r.name AS role_name
                        FROM usuarios u
                        JOIN roles r ON r.id = u.role_id
                        WHERE u.username = %s OR u.email = %s
                        LIMIT 1
                        """,
                        (username, username),
                    )
                    row = cursor.fetchone()
                    if row:
                        role_name = str(row.get("role_name") or role_name)
                        full_name = str(row.get("full_name") or full_name)
            except Exception:
                if "padre" in str(username).lower():
                    role_name = "padre de familia"
                elif "alumno" in str(username).lower() or "estudiante" in str(username).lower() or "lucia" in str(username).lower():
                    role_name = "estudiante"
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

            return self._send_json(
                {
                    "status": "ok",
                    "message": message,
                    "user": {"username": username, "full_name": full_name, "role": role_name},
                    "redirect": _get_redirect_from_role(role_name),
                }
            )

        if path == "/api/auth/face-login":
            username = str(payload.get("username", "usuario.demo"))
            face_signature = str(payload.get("face_signature", "")).strip()
            role_name = "administrador"
            confidence = 0.0

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT r.name AS role_name
                        FROM usuarios u
                        JOIN roles r ON r.id = u.role_id
                        WHERE u.username = %s OR u.email = %s
                        LIMIT 1
                        """,
                        (username, username),
                    )
                    row = cursor.fetchone()
                    if row:
                        role_name = str(row.get("role_name") or role_name)

                    if face_signature:
                        cursor.execute(
                            "SELECT encoding_hash FROM reconocimiento_facial WHERE user_id = (SELECT id FROM usuarios WHERE username = %s OR email = %s LIMIT 1) LIMIT 1",
                            (username, username),
                        )
                        face_row = cursor.fetchone()
                        stored_signature = str(face_row.get("encoding_hash", "")) if face_row else ""
                        confidence = _signature_similarity(face_signature, stored_signature)
                    else:
                        confidence = 0.2
            except Exception:
                confidence = 0.91 if payload.get("image") else 0.2
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

            return self._send_json(
                {
                    "status": "ok" if confidence >= FACE_MATCH_THRESHOLD else "error",
                    "message": "Rostro verificado" if confidence >= FACE_MATCH_THRESHOLD else "No fue posible verificar el rostro",
                    "confidence": confidence,
                    "role": role_name,
                    "redirect": _get_redirect_from_role(role_name),
                    "next_step": "Conectar este endpoint con OpenCV/FaceNet y los embeddings almacenados en MySQL.",
                }
            )

        if path == "/api/auth/face-register":
            username = str(payload.get("username", "")).strip()
            face_signature = str(payload.get("face_signature", "")).strip()

            if not username or not face_signature:
                return self._send_json({"status": "error", "message": "username y face_signature son obligatorios"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT id FROM usuarios WHERE username = %s OR email = %s LIMIT 1", (username, username))
                    user = cursor.fetchone()
                    if not user:
                        return self._send_json({"status": "error", "message": "Usuario no encontrado"}, status=HTTPStatus.BAD_REQUEST)

                    cursor.execute("SELECT id FROM reconocimiento_facial WHERE user_id = %s LIMIT 1", (user["id"],))
                    existing = cursor.fetchone()
                    if existing:
                        cursor.execute(
                            "UPDATE reconocimiento_facial SET encoding_hash = %s, provider = %s, last_verified_at = NOW() WHERE id = %s",
                            (face_signature, "BrowserFaceSignature", existing["id"]),
                        )
                    else:
                        cursor.execute(
                            "INSERT INTO reconocimiento_facial (user_id, encoding_hash, provider, last_verified_at) VALUES (%s, %s, %s, NOW())",
                            (user["id"], face_signature, "BrowserFaceSignature"),
                        )

                return self._send_json({"status": "ok", "message": "Registro facial actualizado correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible registrar FaceID: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/auth/register":
            full_name = str(payload.get("full_name", "")).strip()
            email = str(payload.get("email", "")).strip().lower()
            password = str(payload.get("password", "")).strip()
            role_name = str(payload.get("role", "estudiante")).strip().lower()
            student_code = str(payload.get("student_code", "")).strip()
            grade_level = str(payload.get("grade_level", "")).strip() or "N/A"
            group_name = str(payload.get("group_name", "")).strip() or "N/A"
            relation = str(payload.get("relation", "padre")).strip() or "padre"
            student_identifier = str(payload.get("student_identifier", "")).strip()
            guardian_name = str(payload.get("guardian_name", "")).strip()
            guardian_email = str(payload.get("guardian_email", "")).strip().lower()
            face_signature = str(payload.get("face_signature", "")).strip()

            if role_name not in {"estudiante", "alumno", "padre", "padre de familia"}:
                return self._send_json({"status": "error", "message": "Solo se permite registro para estudiantes y padres"}, status=HTTPStatus.BAD_REQUEST)
            if not all([full_name, email, password]):
                return self._send_json({"status": "error", "message": "Nombre, correo y contrasena son obligatorios"}, status=HTTPStatus.BAD_REQUEST)

            username_base = email.split("@", 1)[0].replace(" ", ".")
            username = username_base

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_extended_tables(connection)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT id FROM usuarios WHERE email = %s OR username = %s LIMIT 1", (email, username))
                    if cursor.fetchone():
                        username = f"{username_base}.{int(datetime.utcnow().timestamp())}"[-80:]

                    normalized_role = "padre de familia" if "padre" in role_name else "estudiante"
                    cursor.execute("SELECT id FROM roles WHERE LOWER(name) = %s LIMIT 1", (normalized_role,))
                    role = cursor.fetchone()
                    if not role:
                        return self._send_json({"status": "error", "message": "Rol no disponible"}, status=HTTPStatus.BAD_REQUEST)

                    cursor.execute(
                        "INSERT INTO usuarios (role_id, full_name, email, username, hashed_password, is_active) VALUES (%s, %s, %s, %s, %s, %s)",
                        (role["id"], full_name, email, username, _hash_password(password), 1),
                    )
                    user_id = cursor.lastrowid

                    if normalized_role == "estudiante":
                        if not student_code:
                            return self._send_json({"status": "error", "message": "La identificacion del alumno es obligatoria"}, status=HTTPStatus.BAD_REQUEST)

                        cursor.execute(
                            "INSERT INTO estudiantes (user_id, student_code, grade_level, group_name, guardian_name, guardian_email) VALUES (%s, %s, %s, %s, %s, %s)",
                            (user_id, student_code, grade_level, group_name, guardian_name, guardian_email),
                        )
                        student_id = cursor.lastrowid

                        if guardian_email:
                            cursor.execute("SELECT id FROM usuarios WHERE email = %s LIMIT 1", (guardian_email,))
                            parent_user = cursor.fetchone()
                            if parent_user:
                                cursor.execute(
                                    "INSERT IGNORE INTO parent_student_links (parent_user_id, student_id, relationship) VALUES (%s, %s, %s)",
                                    (parent_user["id"], student_id, relation),
                                )
                    else:
                        if not student_identifier:
                            return self._send_json({"status": "error", "message": "Debes indicar la identificacion del alumno para vincular el registro"}, status=HTTPStatus.BAD_REQUEST)

                        cursor.execute(
                            """
                            SELECT e.id, u.full_name, u.email
                            FROM estudiantes e
                            JOIN usuarios u ON u.id = e.user_id
                            WHERE e.student_code = %s OR u.username = %s OR u.email = %s
                            LIMIT 1
                            """,
                            (student_identifier, student_identifier, student_identifier),
                        )
                        student = cursor.fetchone()
                        if not student:
                            return self._send_json({"status": "error", "message": "No se encontro estudiante con esa identificacion"}, status=HTTPStatus.BAD_REQUEST)

                        cursor.execute(
                            "INSERT IGNORE INTO parent_student_links (parent_user_id, student_id, relationship) VALUES (%s, %s, %s)",
                            (user_id, student["id"], relation),
                        )
                        cursor.execute(
                            "UPDATE estudiantes SET guardian_name = %s, guardian_email = %s WHERE id = %s",
                            (full_name, email, student["id"]),
                        )

                    if face_signature:
                        cursor.execute(
                            "INSERT INTO reconocimiento_facial (user_id, encoding_hash, provider, last_verified_at) VALUES (%s, %s, %s, NOW())",
                            (user_id, face_signature, "BrowserFaceSignature"),
                        )

                    cursor.execute(
                        "INSERT INTO notificaciones (user_id, title, message, channel, is_read) VALUES (%s, %s, %s, %s, %s)",
                        (
                            user_id,
                            "Registro completado",
                            "Tu cuenta fue creada correctamente. Ya puedes iniciar sesion en la plataforma.",
                            "dashboard",
                            0,
                        ),
                    )

                return self._send_json(
                    {
                        "status": "ok",
                        "message": "Registro completado correctamente",
                        "user": {"username": username, "full_name": full_name, "role": normalized_role},
                        "redirect": "/login",
                    }
                )
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible completar el registro: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/auth/password-recovery":
            identifier = payload.get("username", "") or payload.get("email", "")
            ok, message = _recover_password(str(identifier).strip())
            if ok:
                return self._send_json({"status": "ok", "message": message})
            return self._send_json({"status": "error", "message": message}, status=HTTPStatus.BAD_REQUEST)

        if path == "/api/chat/send":
            from_username = str(payload.get("from_username", "")).strip()
            to_username = str(payload.get("to_username", "")).strip()
            message = str(payload.get("message", "")).strip()

            if not from_username or not to_username or not message:
                return self._send_json({"status": "error", "message": "from_username, to_username y message son obligatorios"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_extended_tables(connection)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT id FROM usuarios WHERE username = %s OR email = %s LIMIT 1", (from_username, from_username))
                    from_user = cursor.fetchone()
                    cursor.execute("SELECT id FROM usuarios WHERE username = %s OR email = %s LIMIT 1", (to_username, to_username))
                    to_user = cursor.fetchone()

                    if not from_user or not to_user:
                        return self._send_json({"status": "error", "message": "No se encontraron usuarios para el chat"}, status=HTTPStatus.BAD_REQUEST)

                    cursor.execute(
                        "INSERT INTO chat_messages (from_user_id, to_user_id, message, is_read) VALUES (%s, %s, %s, %s)",
                        (from_user["id"], to_user["id"], message, 0),
                    )
                    cursor.execute(
                        "INSERT INTO notificaciones (user_id, title, message, channel, is_read) VALUES (%s, %s, %s, %s, %s)",
                        (to_user["id"], "Nuevo mensaje interno", f"Tienes un nuevo mensaje de {from_username}.", "dashboard", 0),
                    )

                return self._send_json({"status": "ok", "message": "Mensaje enviado correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible enviar mensaje: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/teacher/feedback":
            student_username = str(payload.get("student_username", "")).strip()
            teacher_id = int(payload.get("teacher_id", 0) or 0)
            teaching_quality = int(payload.get("teaching_quality", 0) or 0)
            clarity = int(payload.get("clarity", 0) or 0)
            support_level = int(payload.get("support_level", 0) or 0)
            organization_level = int(payload.get("organization_level", 0) or 0)
            motivation_level = int(payload.get("motivation_level", 0) or 0)
            comment = str(payload.get("comment", "")).strip()

            values = [teaching_quality, clarity, support_level, organization_level, motivation_level]
            if not teacher_id or not student_username or any(item < 1 or item > 10 for item in values):
                return self._send_json({"status": "error", "message": "Completa correctamente la evaluacion docente (valores 1 a 10)"}, status=HTTPStatus.BAD_REQUEST)

            overall_score = round(sum(values) / len(values), 2)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_extended_tables(connection)
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT e.id AS student_id
                        FROM estudiantes e
                        JOIN usuarios u ON u.id = e.user_id
                        WHERE u.username = %s OR u.email = %s
                        LIMIT 1
                        """,
                        (student_username, student_username),
                    )
                    student = cursor.fetchone()
                    if not student:
                        return self._send_json({"status": "error", "message": "No se encontro el estudiante"}, status=HTTPStatus.BAD_REQUEST)

                    cursor.execute(
                        """
                        INSERT INTO teacher_feedback (
                            student_id, teacher_id, teaching_quality, clarity, support_level,
                            organization_level, motivation_level, overall_score, comment
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            student["student_id"],
                            teacher_id,
                            teaching_quality,
                            clarity,
                            support_level,
                            organization_level,
                            motivation_level,
                            overall_score,
                            comment,
                        ),
                    )

                return self._send_json({"status": "ok", "message": "Evaluacion docente registrada", "overall_score": overall_score})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible registrar la evaluacion docente: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/assistant/chat":
            role = payload.get("role", "coordinador")
            message = payload.get("message", "")
            return self._send_json({"answer": build_assistant_response(role, message)})

        if path == "/api/admin/notifications/send":
            title = str(payload.get("title", "Aviso institucional")).strip()
            message = str(payload.get("message", "")).strip()
            target_role = str(payload.get("target_role", "estudiante")).strip().lower()
            event_key = str(payload.get("event_key", "aviso_institucional")).strip().lower()
            channel = str(payload.get("channel", "system")).strip().lower()

            if not message:
                return self._send_json({"status": "error", "message": "Debes ingresar un mensaje"}, status=HTTPStatus.BAD_REQUEST)

            if channel not in {"dashboard", "email", "system"}:
                channel = "system"

            try:
                connection = get_mysql_connection(settings)
                _ensure_settings_tables(connection)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT setting_key, setting_value FROM system_settings WHERE setting_key IN (%s, %s, %s, %s)", ("notifications_enabled", "quiet_hours_start", "quiet_hours_end", "critical_events"))
                    settings_rows = cursor.fetchall()
                    settings_map = {str(row.get("setting_key", "")): str(row.get("setting_value", "")) for row in settings_rows}

                    if str(settings_map.get("notifications_enabled", "true")).strip().lower() in {"false", "0", "no"}:
                        return self._send_json({"status": "error", "message": "Las notificaciones globales estan desactivadas"}, status=HTTPStatus.BAD_REQUEST)

                    critical_events = {item.strip().lower() for item in str(settings_map.get("critical_events", "")).split(",") if item.strip()}
                    in_quiet_hours = _is_quiet_hours_now(
                        str(settings_map.get("quiet_hours_start", "22:00")),
                        str(settings_map.get("quiet_hours_end", "06:00")),
                    )
                    if in_quiet_hours and event_key not in critical_events:
                        channel = "dashboard"

                    cursor.execute("SELECT id FROM roles WHERE LOWER(name) = %s LIMIT 1", (target_role,))
                    role = cursor.fetchone()
                    if not role:
                        return self._send_json({"status": "error", "message": "Rol destino no valido"}, status=HTTPStatus.BAD_REQUEST)

                    cursor.execute("SELECT id FROM usuarios WHERE role_id = %s", (role["id"],))
                    recipients = cursor.fetchall()
                    for recipient in recipients:
                        cursor.execute(
                            "INSERT INTO notificaciones (user_id, title, message, channel, is_read) VALUES (%s, %s, %s, %s, %s)",
                            (recipient["id"], title, message, channel, 0),
                        )

                return self._send_json({"status": "ok", "message": f"Notificacion enviada a {len(recipients)} usuarios", "channel": channel, "event_key": event_key})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible enviar notificacion: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/settings/update":
            allowed_keys = {
                "institution_name",
                "institution_email",
                "institution_phone",
                "evaluation_scale",
                "passing_score",
                "notifications_enabled",
                "face_threshold",
            }

            incoming = {key: str(payload.get(key, "")).strip() for key in allowed_keys if key in payload}
            actor = str(payload.get("actor", "admin")).strip() or "admin"
            if not incoming:
                return self._send_json({"status": "error", "message": "No hay parametros validos para actualizar"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_settings_tables(connection)
                with connection.cursor() as cursor:
                    for key, value in incoming.items():
                        cursor.execute(
                            """
                            INSERT INTO system_settings (setting_key, setting_value)
                            VALUES (%s, %s)
                            ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
                            """,
                            (key, value),
                        )
                        cursor.execute(
                            "INSERT INTO settings_audit_log (actor_username, action_key, target_key, details) VALUES (%s, %s, %s, %s)",
                            (actor, "settings.update", key, f"Nuevo valor: {value}"),
                        )
                return self._send_json({"status": "ok", "message": "Configuracion actualizada correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible actualizar configuracion: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/periods":
            period_name = str(payload.get("period_name", "")).strip()
            start_date = str(payload.get("start_date", "")).strip() or None
            end_date = str(payload.get("end_date", "")).strip() or None
            is_active = bool(payload.get("is_active", False))
            actor = str(payload.get("actor", "admin")).strip() or "admin"

            if not period_name:
                return self._send_json({"status": "error", "message": "El nombre del periodo es obligatorio"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_settings_tables(connection)
                with connection.cursor() as cursor:
                    if is_active:
                        cursor.execute("UPDATE academic_periods SET is_active = 0")
                    cursor.execute(
                        "INSERT INTO academic_periods (period_name, start_date, end_date, is_active) VALUES (%s, %s, %s, %s)",
                        (period_name, start_date, end_date, 1 if is_active else 0),
                    )
                    cursor.execute(
                        "INSERT INTO settings_audit_log (actor_username, action_key, target_key, details) VALUES (%s, %s, %s, %s)",
                        (actor, "periods.create", period_name, f"Inicio: {start_date or 'N/D'}, Fin: {end_date or 'N/D'}, Activo: {is_active}"),
                    )
                return self._send_json({"status": "ok", "message": "Periodo academico creado correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible crear periodo: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/periods/activate":
            period_id = int(payload.get("id", 0) or 0)
            actor = str(payload.get("actor", "admin")).strip() or "admin"
            if not period_id:
                return self._send_json({"status": "error", "message": "ID de periodo invalido"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_settings_tables(connection)
                with connection.cursor() as cursor:
                    cursor.execute("UPDATE academic_periods SET is_active = 0")
                    cursor.execute("UPDATE academic_periods SET is_active = 1 WHERE id = %s", (period_id,))
                    cursor.execute("SELECT period_name FROM academic_periods WHERE id = %s LIMIT 1", (period_id,))
                    period = cursor.fetchone()
                    if period:
                        cursor.execute(
                            """
                            INSERT INTO system_settings (setting_key, setting_value)
                            VALUES (%s, %s)
                            ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
                            """,
                            ("active_period", str(period.get("period_name", ""))),
                        )
                        cursor.execute(
                            "INSERT INTO settings_audit_log (actor_username, action_key, target_key, details) VALUES (%s, %s, %s, %s)",
                            (actor, "periods.activate", str(period.get("period_name", "")), "Periodo marcado como activo"),
                        )
                return self._send_json({"status": "ok", "message": "Periodo activo actualizado correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible activar periodo: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/notification-rules":
            rule_id = int(payload.get("id", 0) or 0)
            role_id = int(payload.get("role_id", 0) or 0)
            channel = str(payload.get("channel", "dashboard")).strip().lower()
            event_key = str(payload.get("event_key", "")).strip().lower()
            is_enabled = bool(payload.get("is_enabled", True))
            actor = str(payload.get("actor", "admin")).strip() or "admin"

            if not role_id or not event_key or channel not in {"dashboard", "email", "system"}:
                return self._send_json({"status": "error", "message": "Datos invalidos para regla de notificacion"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_settings_tables(connection)
                with connection.cursor() as cursor:
                    if rule_id:
                        cursor.execute(
                            "UPDATE notification_rules SET role_id = %s, channel = %s, event_key = %s, is_enabled = %s WHERE id = %s",
                            (role_id, channel, event_key, 1 if is_enabled else 0, rule_id),
                        )
                    else:
                        cursor.execute(
                            """
                            INSERT INTO notification_rules (role_id, channel, event_key, is_enabled)
                            VALUES (%s, %s, %s, %s)
                            ON DUPLICATE KEY UPDATE is_enabled = VALUES(is_enabled)
                            """,
                            (role_id, channel, event_key, 1 if is_enabled else 0),
                        )
                    cursor.execute(
                        "INSERT INTO settings_audit_log (actor_username, action_key, target_key, details) VALUES (%s, %s, %s, %s)",
                        (actor, "notifications.rule", f"role:{role_id}|{event_key}", f"Canal: {channel}, Activa: {is_enabled}, Id: {rule_id or 'nuevo'}"),
                    )
                return self._send_json({"status": "ok", "message": "Regla de notificacion guardada"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible guardar regla: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/notification-rules/delete":
            rule_id = int(payload.get("id", 0) or 0)
            actor = str(payload.get("actor", "admin")).strip() or "admin"
            if not rule_id:
                return self._send_json({"status": "error", "message": "ID de regla invalido"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_settings_tables(connection)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT role_id, channel, event_key FROM notification_rules WHERE id = %s LIMIT 1", (rule_id,))
                    existing = cursor.fetchone()
                    if not existing:
                        return self._send_json({"status": "error", "message": "Regla no encontrada"}, status=HTTPStatus.BAD_REQUEST)

                    cursor.execute("DELETE FROM notification_rules WHERE id = %s", (rule_id,))
                    cursor.execute(
                        "INSERT INTO settings_audit_log (actor_username, action_key, target_key, details) VALUES (%s, %s, %s, %s)",
                        (actor, "notifications.rule.delete", f"role:{existing['role_id']}|{existing['event_key']}", f"Canal: {existing['channel']}"),
                    )
                return self._send_json({"status": "ok", "message": "Regla eliminada correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible eliminar regla: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/notification-policy/update":
            quiet_hours_start = str(payload.get("quiet_hours_start", "22:00")).strip()
            quiet_hours_end = str(payload.get("quiet_hours_end", "06:00")).strip()
            critical_events = str(payload.get("critical_events", "alerta_bajo_rendimiento,aviso_critico")).strip().lower()
            actor = str(payload.get("actor", "admin")).strip() or "admin"

            if _parse_time_to_minutes(quiet_hours_start) is None or _parse_time_to_minutes(quiet_hours_end) is None:
                return self._send_json({"status": "error", "message": "Formato de hora invalido. Usa HH:MM"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_settings_tables(connection)
                with connection.cursor() as cursor:
                    for key, value in [
                        ("quiet_hours_start", quiet_hours_start),
                        ("quiet_hours_end", quiet_hours_end),
                        ("critical_events", critical_events),
                    ]:
                        cursor.execute(
                            """
                            INSERT INTO system_settings (setting_key, setting_value)
                            VALUES (%s, %s)
                            ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
                            """,
                            (key, value),
                        )
                    cursor.execute(
                        "INSERT INTO settings_audit_log (actor_username, action_key, target_key, details) VALUES (%s, %s, %s, %s)",
                        (actor, "notifications.policy", "quiet_hours", f"{quiet_hours_start}-{quiet_hours_end}; critical: {critical_events}"),
                    )
                return self._send_json({"status": "ok", "message": "Politica de notificaciones actualizada"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible actualizar politica: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/subject-params":
            subject_id = int(payload.get("subject_id", 0) or 0)
            min_passing_score = float(payload.get("min_passing_score", 7.0) or 7.0)
            warning_threshold = float(payload.get("warning_threshold", 6.0) or 6.0)
            weight_exam = float(payload.get("weight_exam", 0.5) or 0.5)
            weight_tasks = float(payload.get("weight_tasks", 0.3) or 0.3)
            weight_project = float(payload.get("weight_project", 0.2) or 0.2)
            actor = str(payload.get("actor", "admin")).strip() or "admin"

            if not subject_id:
                return self._send_json({"status": "error", "message": "La materia es obligatoria"}, status=HTTPStatus.BAD_REQUEST)

            total_weight = round(weight_exam + weight_tasks + weight_project, 2)
            if total_weight <= 0:
                return self._send_json({"status": "error", "message": "Los pesos de evaluacion deben ser mayores a cero"}, status=HTTPStatus.BAD_REQUEST)

            connection = None
            try:
                connection = get_mysql_connection(settings)
                _ensure_settings_tables(connection)
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO subject_evaluation_params (
                            subject_id, min_passing_score, warning_threshold,
                            weight_exam, weight_tasks, weight_project
                        ) VALUES (%s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                            min_passing_score = VALUES(min_passing_score),
                            warning_threshold = VALUES(warning_threshold),
                            weight_exam = VALUES(weight_exam),
                            weight_tasks = VALUES(weight_tasks),
                            weight_project = VALUES(weight_project)
                        """,
                        (subject_id, min_passing_score, warning_threshold, weight_exam, weight_tasks, weight_project),
                    )
                    cursor.execute(
                        "INSERT INTO settings_audit_log (actor_username, action_key, target_key, details) VALUES (%s, %s, %s, %s)",
                        (
                            actor,
                            "subjects.params",
                            f"subject:{subject_id}",
                            f"Aprobacion: {min_passing_score}, Alerta: {warning_threshold}, Pesos: {weight_exam}/{weight_tasks}/{weight_project}",
                        ),
                    )
                return self._send_json({"status": "ok", "message": "Parametros por materia actualizados"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible guardar parametros de materia: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/users":
            full_name = str(payload.get("full_name", "")).strip()
            email = str(payload.get("email", "")).strip()
            username = str(payload.get("username", "")).strip()
            password = str(payload.get("password", "")).strip()
            role_id = int(payload.get("role_id", 0) or 0)

            if not all([full_name, email, username, password, role_id]):
                return self._send_json({"status": "error", "message": "Todos los campos son obligatorios"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO usuarios (role_id, full_name, email, username, hashed_password, is_active) VALUES (%s, %s, %s, %s, %s, %s)",
                        (role_id, full_name, email, username, _hash_password(password), 1),
                    )
                return self._send_json({"status": "ok", "message": "Usuario creado correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible crear usuario: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/subjects":
            name = str(payload.get("name", "")).strip()
            code = str(payload.get("code", "")).strip()
            credits = int(payload.get("credits", 1) or 1)
            if not name or not code:
                return self._send_json({"status": "error", "message": "Nombre y codigo son obligatorios"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute("INSERT INTO materias (name, code, credits) VALUES (%s, %s, %s)", (name, code, credits))
                return self._send_json({"status": "ok", "message": "Materia creada correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible crear materia: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/evaluations":
            title = str(payload.get("title", "")).strip()
            period = str(payload.get("period", "")).strip()
            subject_id = int(payload.get("subject_id", 0) or 0)
            teacher_id = int(payload.get("teacher_id", 0) or 0)
            weight = float(payload.get("weight", 1) or 1)

            if not title or not period or not subject_id or not teacher_id:
                return self._send_json({"status": "error", "message": "Completa todos los campos de evaluacion"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO evaluaciones (subject_id, teacher_id, title, period, weight, scheduled_at) VALUES (%s, %s, %s, %s, %s, NOW())",
                        (subject_id, teacher_id, title, period, weight),
                    )
                return self._send_json({"status": "ok", "message": "Evaluacion creada correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible crear evaluacion: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/grades":
            evaluation_id = int(payload.get("evaluation_id", 0) or 0)
            student_id = int(payload.get("student_id", 0) or 0)
            score = float(payload.get("score", 0) or 0)
            feedback = str(payload.get("feedback", "")).strip()

            if not evaluation_id or not student_id:
                return self._send_json({"status": "error", "message": "Selecciona evaluacion y estudiante"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO calificaciones (evaluation_id, student_id, score, feedback) VALUES (%s, %s, %s, %s)",
                        (evaluation_id, student_id, score, feedback),
                    )
                return self._send_json({"status": "ok", "message": "Calificacion registrada correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible registrar calificacion: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/users/update":
            user_id = int(payload.get("id", 0) or 0)
            full_name = str(payload.get("full_name", "")).strip()
            email = str(payload.get("email", "")).strip()
            username = str(payload.get("username", "")).strip()
            role_id = int(payload.get("role_id", 0) or 0)
            is_active = 1 if bool(payload.get("is_active", True)) else 0

            if not user_id or not full_name or not email or not username or not role_id:
                return self._send_json({"status": "error", "message": "Datos incompletos para actualizar usuario"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE usuarios SET full_name = %s, email = %s, username = %s, role_id = %s, is_active = %s WHERE id = %s",
                        (full_name, email, username, role_id, is_active, user_id),
                    )
                return self._send_json({"status": "ok", "message": "Usuario actualizado correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible actualizar usuario: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/users/delete":
            user_id = int(payload.get("id", 0) or 0)
            if not user_id:
                return self._send_json({"status": "error", "message": "ID de usuario invalido"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT id FROM estudiantes WHERE user_id = %s LIMIT 1", (user_id,))
                    student = cursor.fetchone()
                    if student:
                        cursor.execute("DELETE FROM asistencias WHERE student_id = %s", (student["id"],))
                        cursor.execute("DELETE FROM calificaciones WHERE student_id = %s", (student["id"],))
                        cursor.execute("DELETE FROM estudiantes WHERE id = %s", (student["id"],))

                    cursor.execute("SELECT id FROM docentes WHERE user_id = %s LIMIT 1", (user_id,))
                    teacher = cursor.fetchone()
                    if teacher:
                        cursor.execute("DELETE FROM evaluaciones WHERE teacher_id = %s", (teacher["id"],))
                        cursor.execute("DELETE FROM docentes WHERE id = %s", (teacher["id"],))

                    cursor.execute("DELETE FROM reconocimiento_facial WHERE user_id = %s", (user_id,))
                    cursor.execute("DELETE FROM notificaciones WHERE user_id = %s", (user_id,))
                    cursor.execute("DELETE FROM usuarios WHERE id = %s", (user_id,))

                return self._send_json({"status": "ok", "message": "Usuario eliminado correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible eliminar usuario: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/subjects/update":
            subject_id = int(payload.get("id", 0) or 0)
            name = str(payload.get("name", "")).strip()
            code = str(payload.get("code", "")).strip()
            credits = int(payload.get("credits", 1) or 1)

            if not subject_id or not name or not code:
                return self._send_json({"status": "error", "message": "Datos incompletos para actualizar materia"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute("UPDATE materias SET name = %s, code = %s, credits = %s WHERE id = %s", (name, code, credits, subject_id))
                return self._send_json({"status": "ok", "message": "Materia actualizada correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible actualizar materia: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/subjects/delete":
            subject_id = int(payload.get("id", 0) or 0)
            if not subject_id:
                return self._send_json({"status": "error", "message": "ID de materia invalido"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT id FROM evaluaciones WHERE subject_id = %s", (subject_id,))
                    evals = cursor.fetchall()
                    for evaluation in evals:
                        cursor.execute("DELETE FROM calificaciones WHERE evaluation_id = %s", (evaluation["id"],))
                    cursor.execute("DELETE FROM evaluaciones WHERE subject_id = %s", (subject_id,))
                    cursor.execute("DELETE FROM asistencias WHERE subject_id = %s", (subject_id,))
                    cursor.execute("DELETE FROM materias WHERE id = %s", (subject_id,))

                return self._send_json({"status": "ok", "message": "Materia eliminada correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible eliminar materia: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/evaluations/update":
            evaluation_id = int(payload.get("id", 0) or 0)
            title = str(payload.get("title", "")).strip()
            period = str(payload.get("period", "")).strip()
            subject_id = int(payload.get("subject_id", 0) or 0)
            teacher_id = int(payload.get("teacher_id", 0) or 0)
            weight = float(payload.get("weight", 1) or 1)

            if not evaluation_id or not title or not period or not subject_id or not teacher_id:
                return self._send_json({"status": "error", "message": "Datos incompletos para actualizar evaluacion"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE evaluaciones SET title = %s, period = %s, subject_id = %s, teacher_id = %s, weight = %s WHERE id = %s",
                        (title, period, subject_id, teacher_id, weight, evaluation_id),
                    )
                return self._send_json({"status": "ok", "message": "Evaluacion actualizada correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible actualizar evaluacion: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        if path == "/api/admin/evaluations/delete":
            evaluation_id = int(payload.get("id", 0) or 0)
            if not evaluation_id:
                return self._send_json({"status": "error", "message": "ID de evaluacion invalido"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute("DELETE FROM calificaciones WHERE evaluation_id = %s", (evaluation_id,))
                    cursor.execute("DELETE FROM evaluaciones WHERE id = %s", (evaluation_id,))
                return self._send_json({"status": "ok", "message": "Evaluacion eliminada correctamente"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible eliminar evaluacion: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

        return self._send_json({"status": "error", "message": "Ruta no encontrada"}, status=HTTPStatus.NOT_FOUND)

    def _read_json(self) -> dict[str, object]:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length == 0:
            return {}

        raw_body = self.rfile.read(content_length).decode("utf-8")
        return json.loads(raw_body or "{}")

    def _send_json(self, payload: object, status: HTTPStatus = HTTPStatus.OK):
        body = json.dumps(payload, default=_json_default).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file_bytes(self, body: bytes, file_name: str):
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", f"attachment; filename={file_name}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), EduVisionHandler)
    print(f"{settings.app_name} disponible en http://127.0.0.1:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    run()
