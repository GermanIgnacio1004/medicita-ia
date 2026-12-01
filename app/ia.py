"""Integración con la API de OpenAI: preguntas frecuentes y resumen de síntomas."""
import json
import logging
import time
from pathlib import Path

from openai import APIConnectionError, InternalServerError, OpenAI, RateLimitError

from app import metricas
from app.config import (CB_ESPERA_SEGUNDOS, CB_FALLOS_MAX, OPENAI_API_KEY, OPENAI_MODEL,
                        OPENAI_REINTENTOS, OPENAI_TIMEOUT)
from app.resiliencia import CircuitBreaker, CircuitoAbierto, con_reintentos

log = logging.getLogger(__name__)
CARPETA_PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
URGENCIAS = {"baja", "media", "alta"}
_cliente = None
# Errores pasajeros de OpenAI (red, servidor, límite de uso): vale la pena reintentar
ERRORES_TEMPORALES = (APIConnectionError, InternalServerError, RateLimitError)
_breaker = CircuitBreaker(fallos_max=CB_FALLOS_MAX, espera=CB_ESPERA_SEGUNDOS)
MENSAJE_RESPALDO = "Ahora no puedo responder. Intenta más tarde o llama al (01) 555-0100."


def cliente() -> OpenAI:
    """Crea el cliente de OpenAI la primera vez que se usa."""
    global _cliente
    if _cliente is None:
        _cliente = OpenAI(api_key=OPENAI_API_KEY, timeout=OPENAI_TIMEOUT, max_retries=0)
    return _cliente


def leer_prompt(nombre: str) -> str:
    return (CARPETA_PROMPTS / nombre).read_text(encoding="utf-8")


def _llamar_openai(tipo: str, **parametros):
    """Llama a OpenAI con reintentos y circuit breaker.

    Si el circuito está abierto lanza CircuitoAbierto al instante (sin esperar timeouts);
    quien llama decide qué respuesta de respaldo dar.
    """
    if not _breaker.permitir():
        metricas.OPENAI_LLAMADAS.labels(tipo, "circuito_abierto").inc()
        metricas.actualizar_circuito(_breaker.estado)
        raise CircuitoAbierto("OpenAI no disponible por ahora")
    inicio = time.perf_counter()
    try:
        respuesta = con_reintentos(
            lambda: cliente().chat.completions.create(**parametros),
            reintentos=OPENAI_REINTENTOS, errores=ERRORES_TEMPORALES)
    except Exception:
        _breaker.fallo()
        metricas.OPENAI_LLAMADAS.labels(tipo, "error").inc()
        raise
    else:
        _breaker.exito()
        metricas.OPENAI_LLAMADAS.labels(tipo, "ok").inc()
        metricas.OPENAI_LATENCIA.labels(tipo).observe(time.perf_counter() - inicio)
        return respuesta
    finally:
        metricas.actualizar_circuito(_breaker.estado)


def responder_pregunta(pregunta: str) -> str:
    """Responde preguntas frecuentes usando el prompt prompts/faq.txt."""
    try:
        respuesta = _llamar_openai(
            "faq",
            model=OPENAI_MODEL,
            temperature=0.3,  # baja: respuestas consistentes, sin inventar
            max_tokens=250,
            messages=[
                {"role": "system", "content": leer_prompt("faq.txt")},
                {"role": "user", "content": pregunta},
            ],
        )
        return respuesta.choices[0].message.content.strip()
    except Exception as error:
        log.error("Error con OpenAI: %s", error)
        return MENSAJE_RESPALDO


def normalizar_triaje(datos: dict, texto_original: str = "") -> dict:
    """Asegura que la respuesta de la IA tenga siempre las claves y valores esperados."""
    urgencia = str(datos.get("urgencia", "media")).lower().strip()
    if urgencia not in URGENCIAS:
        urgencia = "media"
    alarmas = datos.get("senales_alarma") or []
    if not isinstance(alarmas, list):
        alarmas = [str(alarmas)]
    return {
        "resumen": str(datos.get("resumen") or texto_original)[:300],
        "urgencia": urgencia,
        "senales_alarma": alarmas,
        "especialidad_sugerida": str(datos.get("especialidad_sugerida") or "Medicina general"),
    }


def resumir_sintomas(texto: str) -> dict:
    """Convierte lo que escribe el paciente en un resumen estructurado para el médico."""
    try:
        respuesta = _llamar_openai(
            "triaje",
            model=OPENAI_MODEL,
            temperature=0,  # 0: misma entrada, misma salida
            max_tokens=300,
            response_format={"type": "json_object"},  # obliga a responder en JSON
            messages=[
                {"role": "system", "content": leer_prompt("triaje.txt")},
                {"role": "user", "content": f'Paciente: "{texto}"'},
            ],
        )
        datos = json.loads(respuesta.choices[0].message.content)
    except Exception as error:
        log.error("Error al resumir síntomas: %s", error)
        datos = {}
    return normalizar_triaje(datos, texto)


if __name__ == "__main__":
    # Prueba rápida: python -m app.ia
    print(responder_pregunta("¿Cuánto cuesta la consulta de pediatría y qué tengo que llevar?"))
    print(resumir_sintomas("mi hijo tiene fiebre hace 4 días y tose mucho en las noches"))