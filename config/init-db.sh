#!/bin/sh
# Only executed by the PostgreSQL image when initializing an empty volume.
set -eu
psql -v ON_ERROR_STOP=1 --username postgres --dbname postgres <<'SQL'
\getenv secret APP_DB_PASSWORD
CREATE ROLE labstock LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'secret';
CREATE DATABASE labstock OWNER labstock;
CREATE DATABASE labstock_test OWNER labstock;
SQL
