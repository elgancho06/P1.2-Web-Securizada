# La imagen slim reduce componentes; esta etapa instala dependencias en un entorno aislado.
FROM python:3.13-slim-trixie AS builder

WORKDIR /build

COPY requirements.txt .

RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir \
       -r requirements.txt


# La etapa final copia el entorno sin conservar los archivos de construcción.
FROM python:3.13-slim-trixie AS runtime

# Evita bytecode en disco y envía la salida de Python sin búfer a los logs.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# libpq proporciona la biblioteca cliente necesaria para PostgreSQL.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

# UID y GID 10001 identifican al usuario y grupo sin privilegios del servicio.
RUN groupadd --gid 10001 webapp \
    && useradd --uid 10001 \
       --gid 10001 \
       --no-create-home \
       --shell /usr/sbin/nologin \
       webapp

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app

# El código pertenece a root y es legible, pero no modificable, por la aplicación.
COPY --chown=0:0 --chmod=444 app.py .

USER 10001:10001

# Puerto interno de Gunicorn; EXPOSE no lo publica en el host.
EXPOSE 8000

# Gunicorn sirve Flask; desactivar el socket de control evita crear ese punto de acceso.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", \
     "--workers", "2", "--threads", "2", \
     "--worker-tmp-dir", "/tmp", \
     "--no-control-socket", \
     "--timeout", "30", "--access-logfile", "-", \
     "--error-logfile", "-", "app:app"]