from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlparse


try:
    import pymysql
except ImportError:  # pragma: no cover
    pymysql = None


@dataclass(frozen=True)
class DatabaseSettings:
    database_url: str
    app_name: str
    environment: str


def _build_mysql_config(database_url: str) -> dict[str, object]:
    parsed = urlparse(database_url)

    if parsed.scheme not in {"mysql", "mysql+pymysql"}:
        raise ValueError("DATABASE_URL debe usar el esquema mysql o mysql+pymysql")

    database_name = (parsed.path or "").lstrip("/")
    if not database_name:
        raise ValueError("DATABASE_URL debe incluir el nombre de la base de datos")

    return {
        "host": parsed.hostname or "127.0.0.1",
        "port": parsed.port or 3306,
        "user": parsed.username or "root",
        "password": parsed.password or "",
        "database": database_name,
        "charset": "utf8mb4",
        "cursorclass": pymysql.cursors.DictCursor if pymysql else None,
        "autocommit": True,
    }


def get_mysql_connection(settings: DatabaseSettings):
    if pymysql is None:
        raise RuntimeError("pymysql no esta instalado. Ejecuta pip install -r requirements.txt")

    config = _build_mysql_config(settings.database_url)
    return pymysql.connect(**config)


def is_database_available(settings: DatabaseSettings) -> tuple[bool, str | None]:
    try:
        connection = get_mysql_connection(settings)
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 AS ok")
            cursor.fetchone()
        connection.close()
        return True, None
    except Exception as exc:  # pragma: no cover
        return False, str(exc)


def get_settings() -> DatabaseSettings:
    return DatabaseSettings(
        database_url=os.getenv("DATABASE_URL", "mysql+pymysql://root:password@localhost:3306/edu_analytics"),
        app_name=os.getenv("APP_NAME", "EduVision 360"),
        environment=os.getenv("ENVIRONMENT", "development"),
    )
