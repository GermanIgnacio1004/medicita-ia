"""Pruebas de los patrones de resiliencia: reintentos y Circuit Breaker."""
import pytest

from app import ia
from app.resiliencia import CircuitBreaker, con_reintentos


class Reloj:
    """Reloj falso para avanzar el tiempo sin esperar."""
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_reintenta_y_termina_bien():
    llamadas = []

    def inestable():
        llamadas.append(1)
        if len(llamadas) < 3:
            raise ConnectionError("falla pasajera")
        return "ok"

    assert con_reintentos(inestable, reintentos=2, errores=(ConnectionError,), dormir=lambda s: None) == "ok"
    assert len(llamadas) == 3


def test_deja_de_reintentar_al_llegar_al_limite():
    llamadas = []

    def siempre_falla():
        llamadas.append(1)
        raise ConnectionError("caído")

    with pytest.raises(ConnectionError):
        con_reintentos(siempre_falla, reintentos=2, errores=(ConnectionError,), dormir=lambda s: None)
    assert len(llamadas) == 3  # 1 intento + 2 reintentos


def test_no_reintenta_errores_que_no_son_pasajeros():
    llamadas = []

    def mal_configurado():
        llamadas.append(1)
        raise ValueError("clave incorrecta")

    with pytest.raises(ValueError):
        con_reintentos(mal_configurado, reintentos=3, errores=(ConnectionError,), dormir=lambda s: None)
    assert len(llamadas) == 1


def test_breaker_se_abre_tras_fallos_seguidos():
    reloj = Reloj()
    cb = CircuitBreaker(fallos_max=3, espera=30, reloj=reloj)
    for _ in range(2):
        assert cb.permitir()
        cb.fallo()
    assert cb.estado == CircuitBreaker.CERRADO
    cb.permitir()
    cb.fallo()
    assert cb.estado == CircuitBreaker.ABIERTO
    assert cb.permitir() is False


def test_breaker_semiabierto_se_cierra_si_la_prueba_sale_bien():
    reloj = Reloj()
    cb = CircuitBreaker(fallos_max=1, espera=30, reloj=reloj)
    cb.fallo()
    assert cb.estado == CircuitBreaker.ABIERTO
    reloj.t = 31
    assert cb.estado == CircuitBreaker.SEMIABIERTO
    assert cb.permitir() is True    # llamada de prueba
    assert cb.permitir() is False   # solo una a la vez
    cb.exito()
    assert cb.estado == CircuitBreaker.CERRADO


def test_breaker_semiabierto_se_reabre_si_la_prueba_falla():
    reloj = Reloj()
    cb = CircuitBreaker(fallos_max=1, espera=30, reloj=reloj)
    cb.fallo()
    reloj.t = 31
    assert cb.permitir() is True
    cb.fallo()
    assert cb.estado == CircuitBreaker.ABIERTO
    reloj.t = 40  # solo pasaron 9 s desde la nueva apertura
    assert cb.permitir() is False


def test_exito_reinicia_el_conteo_de_fallos():
    cb = CircuitBreaker(fallos_max=3, espera=30, reloj=Reloj())
    cb.fallo()
    cb.fallo()
    cb.exito()
    cb.fallo()
    cb.fallo()
    assert cb.estado == CircuitBreaker.CERRADO


def test_ia_responde_con_respaldo_y_abre_el_circuito(monkeypatch):
    """Si OpenAI falla, el bot sigue respondiendo; tras varios fallos ya ni lo intenta."""
    llamadas = []

    class Falso:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    llamadas.append(1)
                    raise ConnectionError("sin conexión")

    monkeypatch.setattr(ia, "cliente", lambda: Falso)
    monkeypatch.setattr(ia, "ERRORES_TEMPORALES", (ConnectionError,))
    monkeypatch.setattr(ia, "OPENAI_REINTENTOS", 0)
    monkeypatch.setattr(ia, "_breaker", CircuitBreaker(fallos_max=2, espera=60))

    assert ia.responder_pregunta("hola") == ia.MENSAJE_RESPALDO
    assert ia.responder_pregunta("hola") == ia.MENSAJE_RESPALDO
    assert len(llamadas) == 2
    assert ia._breaker.estado == CircuitBreaker.ABIERTO

    assert ia.responder_pregunta("hola") == ia.MENSAJE_RESPALDO  # circuito abierto: sin llamar
    assert len(llamadas) == 2

    triaje = ia.resumir_sintomas("me duele la cabeza")  # el triaje también tiene valores seguros
    assert triaje["urgencia"] == "media"
    assert len(llamadas) == 2
