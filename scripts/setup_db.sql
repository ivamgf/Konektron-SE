-- Konektron SE — banco no modo PostgreSQL (opcional; o padrão é SQLite).
-- Executar conectado ao banco "postgres" como superuser (via scripts/setup_db.ps1).
-- Idempotente: pode rodar várias vezes. A senha vem da variável :app_password.

SELECT format('CREATE ROLE konektron_app LOGIN PASSWORD %L', :'app_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'konektron_app')\gexec

SELECT 'CREATE DATABASE konektron_db OWNER konektron_app ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'konektron_db')\gexec

SELECT 'CREATE DATABASE konektron_test_db OWNER konektron_app ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'konektron_test_db')\gexec

\c konektron_db
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT ALL ON SCHEMA public TO konektron_app;

\c konektron_test_db
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT ALL ON SCHEMA public TO konektron_app;
