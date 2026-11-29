#!/usr/bin/env sh
# Dumps the database now (make backup): data/backups/jap-YYYYmmdd-HHMMSS.sql.gz, or .sql.gz.age
# when JAP_BACKUP_AGE_RECIPIENT is set.
#
# The dump is made inside the app container by the daily backup's own code
# (backend/pipeline/backup.py), not by pg_dump on the host (JAP-8). The daily backup creates the
# backups folder as the container's root, so on live the host's login user could not write
# there, and a dump written from the host was never encrypted. Run in the container, the file
# lands where the daily ones do, with the same name, owner and encryption, and Health lists it.
set -eu
COMPOSE="${COMPOSE:-docker compose -f infra/compose.yaml}"
# Each environment keeps its own backups: data/ for local, data-live/ for live. The app
# container mounts that folder at /data, so DATA_DIR is only named in the message.
DATA_DIR="${DATA_DIR:-data}"
$COMPOSE exec -T app python -m pipeline.backup
echo "On this machine that folder is $DATA_DIR/backups."
