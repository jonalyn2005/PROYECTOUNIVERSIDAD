from __future__ import annotations

DASHBOARD_METRICS = [
    {"label": "Promedio general", "value": "8.7/10", "change": "+0.4 vs periodo anterior", "trend": "up"},
    {"label": "% de aprobacion", "value": "92%", "change": "+3% en 30 dias", "trend": "up"},
    {"label": "Materias en alerta", "value": "4", "change": "2 requieren intervencion", "trend": "neutral"},
    {"label": "Desempeno docente", "value": "88%", "change": "+6% tras acompanamiento", "trend": "up"},
]

STUDENT_PROGRESS = [
    {"student": "Lucia Herrera", "grade_level": "10A", "average": 9.4, "attendance": 98, "risk_level": "bajo"},
    {"student": "Mateo Ruiz", "grade_level": "9B", "average": 7.1, "attendance": 84, "risk_level": "medio"},
    {"student": "Camila Soto", "grade_level": "11A", "average": 6.2, "attendance": 71, "risk_level": "alto"},
    {"student": "Daniel Paredes", "grade_level": "8C", "average": 8.6, "attendance": 93, "risk_level": "bajo"},
]

SUBJECT_ANALYTICS = {
    "labels": ["Matematicas", "Lengua", "Ciencias", "Historia", "Ingles"],
    "series": [7.2, 8.1, 7.8, 8.6, 8.9],
}

PERIOD_COMPARISON = {
    "labels": ["Periodo 1", "Periodo 2", "Periodo 3", "Periodo 4"],
    "series": [7.4, 7.8, 8.1, 8.7],
}

TEACHER_PERFORMANCE = [
    {"teacher": "Sofia Mendoza", "subject": "Matematicas", "teaching_quality": 91, "goal_completion": 89, "participation": 85, "academic_results": 87},
    {"teacher": "Carlos Mejia", "subject": "Lengua", "teaching_quality": 94, "goal_completion": 92, "participation": 90, "academic_results": 93},
    {"teacher": "Ana Torres", "subject": "Ciencias", "teaching_quality": 88, "goal_completion": 86, "participation": 84, "academic_results": 82},
]

NOTIFICATIONS = [
    {"title": "Nueva calificacion registrada", "message": "Matematicas actualizo el examen parcial de 10A.", "channel": "dashboard", "target": "padres"},
    {"title": "Alerta de bajo rendimiento", "message": "Camila Soto descendio por debajo del umbral academico esperado.", "channel": "email", "target": "coordinadores"},
    {"title": "Ausencias detectadas", "message": "Mateo Ruiz acumula 3 faltas consecutivas en Ciencias.", "channel": "system", "target": "docentes"},
]

PARENT_OVERVIEW = {
    "student": "Camila Soto",
    "average": 6.2,
    "attendance": 71,
    "alerts": 3,
    "observations": [
        "Reforzar lectura comprensiva y acompanamiento en casa.",
        "Solicitar tutoria personalizada en Ciencias.",
    ],
}

ACADEMIC_REPORT = {
    "failed_subjects": ["Matematicas", "Ciencias"],
    "group_performance": [82, 79, 86, 90],
    "teacher_stats": [88, 91, 84, 89],
}


def build_assistant_response(role: str, message: str) -> str:
    message_lower = message.lower()

    if "riesgo" in message_lower or "bajo rendimiento" in message_lower:
        return (
            "Detecte estudiantes con riesgo alto en 9B y 11A. La accion recomendada es activar tutoria, "
            "alerta a padres y seguimiento semanal de asistencia."
        )
    if "docente" in message_lower or "profesor" in message_lower:
        return (
            "El mejor indicador docente actual es calidad de ensenanza con 91%. Las mayores oportunidades "
            "estan en participacion estudiantil de Ciencias y Matematicas."
        )
    if "padre" in message_lower or "madre" in message_lower:
        return (
            "Camila Soto mantiene asistencia de 71% y promedio de 6.2. Se recomienda reunion con docente titular "
            "y plan de recuperacion en dos materias."
        )
    if "reporte" in message_lower:
        return (
            f"Como {role}, puedes exportar un reporte con promedio general 8.7, aprobacion 92% y 4 materias en alerta."
        )

    return (
        "Puedo ayudarte a interpretar promedios, detectar alertas academicas, resumir desempeno docente y "
        "preparar recomendaciones para padres y coordinadores."
    )
