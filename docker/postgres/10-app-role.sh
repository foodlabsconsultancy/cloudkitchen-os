#!/bin/bash
# Runs once, when the PostgreSQL volume is first created.
# Creates the non-superuser role the API connects as, so row-level security applies.
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
CREATE ROLE ck_app LOGIN PASSWORD '${APP_DB_PASSWORD}';
GRANT USAGE ON SCHEMA public TO ck_app;
ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ck_app;
ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO ck_app;
SQL
