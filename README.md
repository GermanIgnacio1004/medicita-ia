# MediCita IA — versión cloud

Asistente de citas médicas (bot de Telegram + IA + panel web) desplegado como una arquitectura
cloud con Docker Compose: balanceador de carga, base de datos PostgreSQL, monitoreo,
copias de seguridad y tolerancia a fallos. Proyecto Final de **Servicios Cloud** (UTP).

## Arquitectura

```mermaid
flowchart LR
  U[Recepción / médico<br/>navegador] -->|HTTPS| C[Caddy<br/>:80 y :443]
  C --> N[NGINX<br/>balanceador + clave]
  N --> P1[panel #1]
  N --> P2[panel #2]
  P1 & P2 --> DB[(PostgreSQL)]
  T[Paciente<br/>Telegram] <--> B[bot]
  B --> DB
  B -->|HTTPS| O[API OpenAI]
  DB --> BK[backup diario]
  PR[Prometheus] -.métricas.-> B & CA[cAdvisor] & PE[postgres-exporter]
  G[Grafana :3000] --> PR
```

| Red | Tipo | Quién está |
|---|---|---|
| `net_public` | DMZ | Caddy (puertos 80 y 443), NGINX, Grafana, Prometheus (Grafana y Prometheus solo en `localhost`; Grafana se publica por NGINX en `/grafana/`) |
| `net_app` | interna | panel, NGINX, monitoreo, bot |
| `net_data` | interna | PostgreSQL, backup, bot, panel, postgres-exporter |
| `net_egress` | salida a Internet | solo el bot (Telegram y OpenAI) |

La base de datos no tiene salida a Internet ni puertos publicados.

## Cómo levantarlo

Necesitas Docker Desktop, Git y las claves del bot de Telegram y de OpenAI.

```powershell
git clone https://github.com/kimberlypaz/medicita-ia.git
cd medicita-ia
Copy-Item .env.example .env      # completa TELEGRAM_TOKEN, OPENAI_API_KEY y las claves de PostgreSQL y Grafana
docker compose up -d --build
docker compose ps                # todos deben quedar "Up" / "healthy"
docker compose exec bot python -m app.datos_demo   # opcional: citas de ejemplo
```

| Qué | Dónde |
|---|---|
| Panel de recepción | http://localhost |
| Grafana (usuario `admin`) | http://localhost/grafana/ → carpeta *MediCita IA* |
| Prometheus (targets) | http://localhost:9090/targets |

## Despliegue en la nube (Azure)

El profesor debe poder entrar solo con un link: la guía **[docs/DESPLIEGUE_AZURE.md](docs/DESPLIEGUE_AZURE.md)**
explica cómo crear la máquina virtual en Azure, instalar Docker y levantar este mismo proyecto con HTTPS y clave de acceso.
Las variables `PANEL_USER`, `PANEL_PASSWORD`, `SITE_ADDRESS` y `PUBLIC_URL` del `.env` controlan eso.

Para programar sin Docker (SQLite local) sigue valiendo la guía anterior: no definas `DATABASE_URL`.

## Demostraciones para la sustentación

| Qué demostrar | Comando | Qué se ve |
|---|---|---|
| Balanceo de carga | `docker compose logs nginx` | cada petición muestra `upstream=` con la IP de una réplica distinta |
| Escalar horizontalmente | `docker compose up -d --scale panel=4` | en ~5 s NGINX empieza a usar las 4 réplicas (Grafana: *Réplicas del panel*) |
| Caída de una réplica | `docker stop medicita-ia-panel-1` | el panel sigue respondiendo por http://localhost |
| Caída del bot | `docker kill medicita-ia-bot-1` | Docker lo reinicia solo (`restart: unless-stopped`) |
| OpenAI caído (circuit breaker) | `docker network disconnect medicita-ia_net_egress medicita-ia-bot-1` y escribirle al bot | tras 3 fallos el circuito pasa a *abierto* (Grafana) y el bot responde al instante con el mensaje de respaldo; al reconectar con `docker network connect ...` se cierra solo |
| Copia de seguridad | `./scripts/backup.sh` | aparece un `.dump` en `backups/` |
| Recuperación | `docker compose stop bot panel` → `./scripts/restore.sh <archivo>.dump` → `docker compose start bot panel` | los datos vuelven |
| Prueba de carga | `docker run --rm --network medicita-ia_net_public -v "${PWD}/scripts:/scripts" grafana/k6 run /scripts/carga.js` (si el panel tiene clave: añade `-e PANEL_USER=... -e PANEL_PASSWORD=...`) | CPU de NGINX y panel suben en Grafana; k6 reporta p95 y % de errores |

## Qué cambió respecto a la versión original

- **SQLite → PostgreSQL** (`DATABASE_URL`). `chat_id` pasó a `BigInteger`, porque los IDs de Telegram superan el rango de `INTEGER`. Con varios contenedores iniciando a la vez, `init_db` usa un bloqueo de PostgreSQL y reintenta hasta que la base esté lista.
- **Resiliencia** (`app/resiliencia.py`): reintentos con espera creciente y **Circuit Breaker** para las llamadas a OpenAI; el mensaje de respaldo ya existente se mantiene.
- **Métricas** (`app/metricas.py`): el bot publica citas agendadas/canceladas, recordatorios, llamadas y latencia de OpenAI y el estado del circuito en `:8000/metrics`.
- **Infraestructura**: `docker-compose.yml` con 4 redes, NGINX, réplicas del panel, healthchecks, backup diario, Prometheus, Grafana (con panel ya provisionado), cAdvisor y postgres-exporter.
- **Imagen Docker** más segura: el proceso corre como usuario sin privilegios.
- **CI**: además de pytest, se prueba contra un PostgreSQL real y se valida el `docker-compose.yml` antes de publicar la imagen.

## Decisiones de diseño (para explicar)

- **El bot va en una sola réplica**: usa *long polling* y Telegram no admite dos instancias con el mismo token (error *Conflict*). Se protege con healthcheck y reinicio automático. Escalarlo exigiría pasar a *webhooks*.
- **El panel no guarda estado** (todo está en PostgreSQL), por eso se puede escalar detrás de NGINX.
- **Escalado manual**: Compose no autoescala. La política de autoescalado (por CPU) se describe en el informe y se implementaría con un HPA en Kubernetes.
- **Limitaciones**: el acceso al panel es una sola clave compartida (no hay usuarios por rol); todo corre en una sola máquina virtual, por lo que no hay alta disponibilidad real de la base de datos (no hay réplica de PostgreSQL; la recuperación es con copias).
