from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class LoginRequest:
    username: str
    password: str


@dataclass(frozen=True)
class FaceLoginRequest:
    username: str
    image: str


@dataclass(frozen=True)
class AssistantRequest:
    role: Literal["administrador", "coordinador", "docente", "padre", "estudiante"]
    message: str


@dataclass(frozen=True)
class GenericMessage:
    status: str
    message: str


@dataclass(frozen=True)
class StudentSummary:
    student: str
    grade_level: str
    average: float
    attendance: int
    risk_level: Literal["alto", "medio", "bajo"]


@dataclass(frozen=True)
class TeacherSummary:
    teacher: str
    subject: str
    teaching_quality: float
    goal_completion: float
    participation: float
    academic_results: float


@dataclass(frozen=True)
class DashboardMetric:
    label: str
    value: str
    change: str
    trend: Literal["up", "down", "neutral"]
