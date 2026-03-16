from __future__ import annotations

import os
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def run_sql_file(connection, sql_file: Path) -> None:
    content = sql_file.read_text(encoding="utf-8")
    statements: list[str] = []
    buffer: list[str] = []

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("--"):
            continue
        buffer.append(raw_line)
        if line.endswith(";"):
            statements.append("\n".join(buffer).strip())
            buffer = []

    if buffer:
        statements.append("\n".join(buffer).strip())

    with connection.cursor() as cursor:
        for statement in statements:
            if statement.endswith(";"):
                statement = statement[:-1]
            if statement.strip():
                cursor.execute(statement)


def main() -> int:
    load_env(ROOT / ".env")

    admin_user = os.getenv("MYSQL_ADMIN_USER", "root")
    admin_password = os.getenv("MYSQL_ADMIN_PASSWORD", "")
    host = os.getenv("MYSQL_HOST", "127.0.0.1")
    port = int(os.getenv("MYSQL_PORT", "3306"))

    try:
        connection = pymysql.connect(
            host=host,
            port=port,
            user=admin_user,
            password=admin_password,
            autocommit=True,
            charset="utf8mb4",
        )
    except Exception as exc:
        print(f"No se pudo conectar como admin MySQL: {exc}")
        print("Define MYSQL_ADMIN_USER y MYSQL_ADMIN_PASSWORD en .env y reintenta.")
        return 1

    try:
        print("Aplicando create_app_user.sql ...")
        run_sql_file(connection, SQL_DIR / "create_app_user.sql")

        print("Aplicando schema.sql ...")
        run_sql_file(connection, SQL_DIR / "schema.sql")

        print("Aplicando seed.sql ...")
        run_sql_file(connection, SQL_DIR / "seed.sql")
    finally:
        connection.close()

    print("MySQL inicializado correctamente para EduVision 360.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
