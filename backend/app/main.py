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
    "/admin": "admin.html",
    "/alumno": "student.html",
    "/padre": "parent.html",
}


def _safe_ratio(numerator: float, denominator: float) -> float:
    return 0.0 if denominator == 0 else numerator / denominator


def _get_redirect_from_role(role_name: str) -> str:
    role = role_name.lower().strip()
    if role in {"administrador", "coordinador", "docente"}:
        return "/admin"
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

        if path == "/api/auth/password-recovery":
            identifier = payload.get("username", "") or payload.get("email", "")
            ok, message = _recover_password(str(identifier).strip())
            if ok:
                return self._send_json({"status": "ok", "message": message})
            return self._send_json({"status": "error", "message": message}, status=HTTPStatus.BAD_REQUEST)

        if path == "/api/assistant/chat":
            role = payload.get("role", "coordinador")
            message = payload.get("message", "")
            return self._send_json({"answer": build_assistant_response(role, message)})

        if path == "/api/admin/notifications/send":
            title = str(payload.get("title", "Aviso institucional")).strip()
            message = str(payload.get("message", "")).strip()
            target_role = str(payload.get("target_role", "estudiante")).strip().lower()

            if not message:
                return self._send_json({"status": "error", "message": "Debes ingresar un mensaje"}, status=HTTPStatus.BAD_REQUEST)

            try:
                connection = get_mysql_connection(settings)
                with connection.cursor() as cursor:
                    cursor.execute("SELECT id FROM roles WHERE LOWER(name) = %s LIMIT 1", (target_role,))
                    role = cursor.fetchone()
                    if not role:
                        return self._send_json({"status": "error", "message": "Rol destino no valido"}, status=HTTPStatus.BAD_REQUEST)

                    cursor.execute("SELECT id FROM usuarios WHERE role_id = %s", (role["id"],))
                    recipients = cursor.fetchall()
                    for recipient in recipients:
                        cursor.execute(
                            "INSERT INTO notificaciones (user_id, title, message, channel, is_read) VALUES (%s, %s, %s, %s, %s)",
                            (recipient["id"], title, message, "system", 0),
                        )

                return self._send_json({"status": "ok", "message": f"Notificacion enviada a {len(recipients)} usuarios"})
            except Exception as exc:
                return self._send_json({"status": "error", "message": f"No fue posible enviar notificacion: {exc}"}, status=HTTPStatus.BAD_REQUEST)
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
