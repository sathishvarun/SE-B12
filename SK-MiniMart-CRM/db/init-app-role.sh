#!/bin/bash
# Runs once when the PostgreSQL container is first created.
# The app connects as "crmapp", a normal (non-superuser) role, so row-level security applies to it.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<SQL
CREATE ROLE crmapp LOGIN PASSWORD '${APP_DB_PASSWORD}';
CREATE DATABASE crm OWNER crmapp;
SQL
