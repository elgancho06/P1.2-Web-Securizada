from flask import Flask, request, jsonify
from pathlib import Path
from socket import gethostname
import psycopg

app = Flask(__name__)
# Identifica la réplica que atiende cada respuesta.
HOSTNAME = gethostname()

# El secreto se lee al conectar y no se incluye en la imagen.
def connect():
    return psycopg.connect(
        host="db", dbname="webdb", user="webapp", connect_timeout=3,
        password=Path("/run/secrets/db_app_password").read_text().strip())

@app.after_request
def identify_node(response):
    response.headers["X-Hostname"] = HOSTNAME
    return response

# POST inserta un registro válido; GET y POST devuelven el listado.
@app.route("/", methods=["GET", "POST"])
def records():
    # El contexto confirma o revierte la transacción y cierra la conexión.
    with connect() as conn:
        if request.method == "POST":
            content = request.form.get("content", "").strip()
            # Solo se aceptan textos no vacíos de hasta 255 caracteres.
            if not 1 <= len(content) <= 255:
                return jsonify(hostname=HOSTNAME, error="Invalid content"), 400
            # Los parámetros separan los datos de la sentencia SQL.
            conn.execute("INSERT INTO records (content) VALUES (%s)", (content,))
        rows = conn.execute("SELECT id, content, created_at FROM records ORDER BY id").fetchall()
    return jsonify(hostname=HOSTNAME, records=rows)

# Comprueba conectividad y acceso de lectura a la tabla.
@app.get("/health")
def health():
    with connect() as conn:
        conn.execute("SELECT 1 FROM records LIMIT 1")
    return jsonify(status="healthy", hostname=HOSTNAME)