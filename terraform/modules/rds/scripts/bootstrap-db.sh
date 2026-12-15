#!/bin/sh
# Idempotent logical-database + role bootstrap for the shared RDS
# instance. Runs inside a one-off Fargate task (see terraform/modules/rds)
# launched from `terraform apply` via a `null_resource` local-exec that
# calls `aws ecs run-task` + `aws ecs wait tasks-stopped` — this script
# itself only ever runs *inside the VPC* (the task lands in the same
# public subnets as the app, see modules/network), so it can reach the
# private-subnet RDS instance without any Terraform-runner-to-RDS network
# path (GitHub Actions runners are never inside the VPC).
#
# Required environment variables (set via ECS run-task container
# overrides, see modules/rds/main.tf):
#   PGHOST, PGPORT, PGUSER, PGPASSWORD   - master/admin creds
#   NEW_DB_NAME, NEW_DB_USER, NEW_DB_PASSWORD - the per-env logical DB/role
set -eu

# Admin commands below don't pass `-d`, so without this libpq would
# default to a database named after PGUSER ("pizza_admin") — which
# doesn't exist, only the instance's configured db_name ("postgres")
# does. That caused every admin psql call to fail with "database
# \"pizza_admin\" does not exist" (reported as psql exit code 2,
# indistinguishable from a real connection failure).
export PGDATABASE=postgres

# A just-created RDS instance can report "available" via the API for a
# short window before it's actually accepting connections yet (more
# likely when several db-init tasks for dev/staging/prod all hit it at
# once on first apply). Wait for it instead of failing immediately.
echo "Waiting for ${PGHOST}:${PGPORT} to accept connections..."
i=0
until pg_isready -h "${PGHOST}" -p "${PGPORT}" -U "${PGUSER}" -q; do
  i=$((i + 1))
  if [ "$i" -ge 30 ]; then
    echo "Timed out waiting for Postgres to become ready" >&2
    exit 1
  fi
  sleep 5
done
echo "Postgres is ready."

echo "Bootstrapping database '${NEW_DB_NAME}' / role '${NEW_DB_USER}'..."

DB_EXISTS=$(psql -tAc "SELECT 1 FROM pg_database WHERE datname = '${NEW_DB_NAME}'")
if [ "$DB_EXISTS" != "1" ]; then
  echo "Creating database ${NEW_DB_NAME}..."
  psql -c "CREATE DATABASE \"${NEW_DB_NAME}\";"
else
  echo "Database ${NEW_DB_NAME} already exists, skipping."
fi

ROLE_EXISTS=$(psql -tAc "SELECT 1 FROM pg_roles WHERE rolname = '${NEW_DB_USER}'")
if [ "$ROLE_EXISTS" != "1" ]; then
  echo "Creating role ${NEW_DB_USER}..."
  psql -c "CREATE ROLE \"${NEW_DB_USER}\" WITH LOGIN PASSWORD '${NEW_DB_PASSWORD}';"
else
  echo "Role ${NEW_DB_USER} already exists, updating password..."
  psql -c "ALTER ROLE \"${NEW_DB_USER}\" WITH PASSWORD '${NEW_DB_PASSWORD}';"
fi

# Least privilege: the per-env role only owns/can access its own logical
# database, not the other two environments' databases.
psql -c "GRANT ALL PRIVILEGES ON DATABASE \"${NEW_DB_NAME}\" TO \"${NEW_DB_USER}\";"
psql -d "${NEW_DB_NAME}" -c "GRANT ALL ON SCHEMA public TO \"${NEW_DB_USER}\";"
psql -d "${NEW_DB_NAME}" -c "ALTER DATABASE \"${NEW_DB_NAME}\" OWNER TO \"${NEW_DB_USER}\";"

# PostGIS: app uses geospatial columns (pizzeria lat/lng). The extension
# must be created by a superuser inside the target database.
psql -d "${NEW_DB_NAME}" -c "CREATE EXTENSION IF NOT EXISTS postgis;"

echo "Done."
