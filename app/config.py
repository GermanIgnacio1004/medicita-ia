"""Configuración: lee las claves del archivo .env y define la hora local."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
RECEPCION_CHAT_ID = os.getenv("RECEPCION_CHAT_ID", "")
DB_PATH = os.getenv("DB_PATH", "data/citas.db")  # solo se usa si no hay DATABASE_URL (SQLite local)
DATABASE_URL = os.getenv("DATABASE_URL", "")  # PostgreSQL en la nube, p. ej. postgresql+psycopg2://...

# Resiliencia frente a OpenAI (reintentos y circuit breaker)
OPENAI_TIMEOUT = float(os.getenv("OPENAI_TIMEOUT", "15"))
OPENAI_REINTENTOS = int(os.getenv("OPENAI_REINTENTOS", "2"))
CB_FALLOS_MAX = int(os.getenv("CB_FALLOS_MAX", "3"))
CB_ESPERA_SEGUNDOS = float(os.getenv("CB_ESPERA_SEGUNDOS", "30"))

# Puerto donde el bot publica sus métricas para Prometheus
METRICS_PORT = int(os.getenv("METRICS_PORT", "8000"))
ZONA_HORARIA = "America/Lima"


def ahora() -> datetime:
    """Fecha y hora actual de Lima, sin zona horaria (así se guarda en la base)."""
    return datetime.now(ZoneInfo(ZONA_HORARIA)).replace(tzinfo=None)