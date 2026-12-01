"""Métricas del bot para Prometheus (se leen en http://bot:8000/metrics)."""
from prometheus_client import Counter, Gauge, Histogram, start_http_server

CITAS_AGENDADAS = Counter("medicita_citas_agendadas_total", "Citas confirmadas", ["urgencia"])
CITAS_CANCELADAS = Counter("medicita_citas_canceladas_total", "Citas canceladas por pacientes")
RECORDATORIOS = Counter("medicita_recordatorios_enviados_total", "Recordatorios enviados")
OPENAI_LLAMADAS = Counter("medicita_openai_llamadas_total", "Llamadas a OpenAI",
                          ["tipo", "resultado"])  # resultado: ok, error, circuito_abierto
OPENAI_LATENCIA = Histogram("medicita_openai_latencia_segundos", "Tiempo de respuesta de OpenAI",
                            ["tipo"], buckets=(0.5, 1, 2, 3, 5, 10, 20))
CIRCUITO = Gauge("medicita_openai_circuito_estado", "Circuit breaker de OpenAI: 0 cerrado, 1 semiabierto, 2 abierto")

_ESTADOS = {"cerrado": 0, "semiabierto": 1, "abierto": 2}
CIRCUITO.set(0)


def actualizar_circuito(estado: str) -> None:
    CIRCUITO.set(_ESTADOS[estado])


def iniciar_servidor(puerto: int) -> None:
    start_http_server(puerto)
