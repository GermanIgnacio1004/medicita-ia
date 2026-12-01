"""Modelos de la base de datos y datos iniciales de médicos.

En la nube se usa PostgreSQL (variable DATABASE_URL). Si no está definida,
se usa un archivo SQLite local para programar y probar sin contenedores.
"""
import logging
import time as _time
from datetime import datetime
from pathlib import Path

from sqlalchemy import BigInteger, ForeignKey, String, Text, create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from app.config import DATABASE_URL, DB_PATH

log = logging.getLogger(__name__)
LOCK_INIT = 727274  # clave del bloqueo: solo un contenedor a la vez prepara la base


class Base(DeclarativeBase):
    pass


class Medico(Base):
    __tablename__ = "medicos"
    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100))
    especialidad: Mapped[str] = mapped_column(String(50))


class Paciente(Base):
    __tablename__ = "pacientes"
    id: Mapped[int] = mapped_column(primary_key=True)
    # ID del chat de Telegram: puede superar los 2 000 millones, por eso BigInteger
    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    nombre: Mapped[str] = mapped_column(String(100))


class Cita(Base):
    __tablename__ = "citas"
    id: Mapped[int] = mapped_column(primary_key=True)
    paciente_id: Mapped[int] = mapped_column(ForeignKey("pacientes.id"))
    medico_id: Mapped[int] = mapped_column(ForeignKey("medicos.id"))
    fecha_hora: Mapped[datetime]
    sintomas: Mapped[str] = mapped_column(Text, default="")
    resumen_ia: Mapped[str] = mapped_column(Text, default="")
    urgencia: Mapped[str] = mapped_column(String(10), default="baja")  # baja, media, alta
    estado: Mapped[str] = mapped_column(String(15), default="programada")  # o cancelada
    recordatorio_enviado: Mapped[bool] = mapped_column(default=False)

    paciente: Mapped[Paciente] = relationship()
    medico: Mapped[Medico] = relationship()


def crear_engine(ruta: str = DB_PATH):
    if DATABASE_URL:
        # pre_ping: si la conexión se cayó (p. ej. se reinició la base), se reabre sola
        return create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5, max_overflow=5)
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{ruta}")


engine = crear_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

MEDICOS_INICIALES = [
    ("Dra. Ana Torres", "Medicina general"),
    ("Dr. Luis Ramos", "Medicina general"),
    ("Dra. Carmen Díaz", "Pediatría"),
    ("Dr. Jorge Salas", "Cardiología"),
    ("Dra. Rosa Vega", "Dermatología"),
]


def _preparar() -> None:
    """Crea las tablas y carga los médicos. Con PostgreSQL usa un bloqueo para que
    el bot y las réplicas del panel no lo hagan al mismo tiempo."""
    con = engine.connect()
    es_postgres = engine.dialect.name == "postgresql"
    try:
        if es_postgres:
            con.execute(text("SELECT pg_advisory_lock(:k)"), {"k": LOCK_INIT})
        Base.metadata.create_all(engine)
        with SessionLocal() as s:
            if s.query(Medico).count() == 0:
                s.add_all([Medico(nombre=n, especialidad=e) for n, e in MEDICOS_INICIALES])
                s.commit()
    finally:
        try:
            if es_postgres:
                con.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LOCK_INIT})
        except Exception:  # si la conexión se cayó, el bloqueo se libera solo
            pass
        con.close()


def init_db(intentos: int = 30, espera: float = 2.0) -> None:
    """Prepara la base. Si todavía no está lista (arranque de los contenedores), reintenta."""
    for n in range(1, intentos + 1):
        try:
            _preparar()
            return
        except OperationalError as error:
            if n == intentos:
                raise
            log.warning("Base de datos no disponible (intento %s/%s): %s", n, intentos,
                        str(error).splitlines()[0])
            _time.sleep(espera)


if __name__ == "__main__":
    init_db()
    print("Base de datos lista en", DATABASE_URL.split("@")[-1] if DATABASE_URL else DB_PATH)
