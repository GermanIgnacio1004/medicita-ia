#!/bin/sh
# Restaura la base desde una copia de la carpeta backups/.
# Antes conviene detener la aplicación:  docker compose stop bot panel
# Uso: ./scripts/restore.sh medicita_20261201_070000.dump
[ -z "$1" ] && echo "Indica el archivo: ./scripts/restore.sh <archivo.dump>" && exit 1
docker compose exec -T backup sh -c 'pg_restore --clean --if-exists --no-owner -d "$PGDATABASE" "/backups/$1"' _ "$1"
