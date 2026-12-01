FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
# Usuario sin privilegios: si alguien vulnera el bot, no es administrador del contenedor
RUN useradd --create-home --uid 1000 medicita && mkdir -p /app/data && chown -R medicita:medicita /app
COPY --chown=medicita:medicita . .
USER medicita
CMD ["python", "-m", "app.bot"]
