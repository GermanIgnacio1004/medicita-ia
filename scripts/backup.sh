#!/bin/sh
# Copia manual de la base de datos (además de la copia diaria automática del servicio "backup").
# Uso: ./scripts/backup.sh
docker compose exec -T backup sh -c 'pg_dump -Fc > /backups/medicita_manual_$(date +%Y%m%d_%H%M%S).dump && ls -1t /backups'
