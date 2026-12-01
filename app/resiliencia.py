"""Patrones de resiliencia: reintentos con espera creciente y Circuit Breaker."""
import random
import threading
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class CircuitoAbierto(Exception):
    """El servicio externo está marcado como caído: no se intenta llamarlo."""


class CircuitBreaker:
    """Interruptor de circuito.

    CERRADO     -> las llamadas pasan con normalidad.
    ABIERTO     -> tras `fallos_max` fallos seguidos, se bloquean las llamadas
                   durante `espera` segundos (respuesta inmediata, sin esperar timeouts).
    SEMIABIERTO -> pasado ese tiempo se deja pasar UNA llamada de prueba:
                   si sale bien se cierra; si falla, se vuelve a abrir.
    """
    CERRADO, SEMIABIERTO, ABIERTO = "cerrado", "semiabierto", "abierto"

    def __init__(self, fallos_max: int = 3, espera: float = 30.0, reloj=time.monotonic):
        self._fallos_max = fallos_max
        self._espera = espera
        self._reloj = reloj
        self._lock = threading.Lock()
        self._fallos = 0
        self._abierto_desde = None
        self._probando = False

    def _estado(self) -> str:
        if self._abierto_desde is None:
            return self.CERRADO
        if self._reloj() - self._abierto_desde >= self._espera:
            return self.SEMIABIERTO
        return self.ABIERTO

    @property
    def estado(self) -> str:
        with self._lock:
            return self._estado()

    def permitir(self) -> bool:
        with self._lock:
            estado = self._estado()
            if estado == self.CERRADO:
                return True
            if estado == self.ABIERTO:
                return False
            if self._probando:  # ya hay una llamada de prueba en curso
                return False
            self._probando = True
            return True

    def exito(self) -> None:
        with self._lock:
            self._fallos = 0
            self._abierto_desde = None
            self._probando = False

    def fallo(self) -> None:
        with self._lock:
            self._probando = False
            self._fallos += 1
            if self._fallos >= self._fallos_max or self._abierto_desde is not None:
                self._abierto_desde = self._reloj()


def con_reintentos(funcion: Callable[[], T], reintentos: int = 2, pausa: float = 0.5,
                   errores: tuple = (Exception,), dormir=time.sleep) -> T:
    """Ejecuta `funcion`; si falla con uno de `errores`, reintenta esperando
    pausa, 2*pausa, 4*pausa... (más un poco de azar para no sincronizar reintentos)."""
    intento = 0
    while True:
        try:
            return funcion()
        except errores:
            if intento >= reintentos:
                raise
            dormir(pausa * (2 ** intento) + random.uniform(0, 0.1))
            intento += 1
