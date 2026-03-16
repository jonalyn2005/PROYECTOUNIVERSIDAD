from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Role:
    id: int
    name: str
    description: str


@dataclass(frozen=True)
class User:
    id: int
    role_id: int
    full_name: str
    email: str
    username: str


@dataclass(frozen=True)
class Student:
    id: int
    user_id: int
    student_code: str
    grade_level: str
    group_name: str


@dataclass(frozen=True)
class Teacher:
    id: int
    user_id: int
    employee_code: str
    specialty: str


@dataclass(frozen=True)
class Subject:
    id: int
    name: str
    code: str
    credits: int = 1


@dataclass(frozen=True)
class Evaluation:
    id: int
    subject_id: int
    teacher_id: int
    title: str
    period: str
    weight: float = 1.0


@dataclass(frozen=True)
class Grade:
    id: int
    evaluation_id: int
    student_id: int
    score: float
    feedback: str | None = None


@dataclass(frozen=True)
class Attendance:
    id: int
    student_id: int
    subject_id: int
    status: str


@dataclass(frozen=True)
class Notification:
    id: int
    user_id: int
    title: str
    message: str
    channel: str


@dataclass(frozen=True)
class FacialRecognition:
    id: int
    user_id: int
    encoding_hash: str
    provider: str = "FaceNet"
