-- Ejecutar como usuario administrador/root de MySQL
CREATE DATABASE IF NOT EXISTS edu_analytics CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'eduvision_app'@'localhost' IDENTIFIED BY 'EduVision2026!';
CREATE USER IF NOT EXISTS 'eduvision_app'@'127.0.0.1' IDENTIFIED BY 'EduVision2026!';

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX ON edu_analytics.* TO 'eduvision_app'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX ON edu_analytics.* TO 'eduvision_app'@'127.0.0.1';

FLUSH PRIVILEGES;
