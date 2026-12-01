"""Prueba contra PostgreSQL real. Solo corre si existe TEST_DATABASE_URL (en GitHub Actions sí)."""
import os
from datetime import datetime, time, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import citas
from app.config import ahora
from app.database import Base, Medico

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Define TEST_DATABASE_URL para probar con PostgreSQL")


def test_agenda_en_postgres_con_chat_id_grande():
    engine = create_engine(URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    try:
        with sessionmaker(bind=engine, expire_on_commit=False)() as s:
            s.add(Medico(nombre="Dra. Prueba", especialidad="Pediatría"))
            s.commit()
            chat_id = 7_000_000_000  # los IDs de Telegram pueden superar los 2 000 millones
            p = citas.obtener_o_crear_paciente(s, chat_id, "Ana")
            manana = datetime.combine((ahora() + timedelta(days=1)).date(), time(9, 0))
            citas.agendar_cita(s, p.id, 1, manana)
            assert len(citas.citas_de_paciente(s, chat_id)) == 1
    finally:
        Base.metadata.drop_all(engine)
