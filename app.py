"""
Black-White Bakery (BWB) Algorithm Simulator — Versión Web
============================================================
Backend Flask. Cada visitante obtiene su propia simulación
independiente (identificada con una cookie de sesión). Los eventos
se guardan en PostgreSQL (Neon) si la variable de entorno
DATABASE_URL está configurada; si no, la app sigue funcionando
solo con el historial en memoria (sin persistencia).

BD: usa las tablas 'ubicaciones' y 'eventos_mapa'.
"""

import io
import os
import uuid
from datetime import datetime
from threading import Lock

from flask import Flask, jsonify, render_template, send_file, session

import psycopg2
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                 TableStyle)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "cambia-esta-clave-en-produccion")

DATABASE_URL = os.environ.get("DATABASE_URL")  # Neon te entrega esta cadena de conexión


# ─────────────────────────────────────────────────────────
#  LÓGICA DEL ALGORITMO BWB (idéntica a la versión de escritorio)
# ─────────────────────────────────────────────────────────

class Proceso:
    def __init__(self, pid):
        self.id = pid
        self.status = "IDLE"      # IDLE | WAITING | CRITICAL
        self.numero = 0
        self.color = "Ninguno"

    def reset(self):
        self.status = "IDLE"
        self.numero = 0
        self.color = "Ninguno"

    def to_dict(self):
        return {"id": self.id, "status": self.status, "numero": self.numero, "color": self.color}


class BWBEstado:
    def __init__(self):
        self.lock = Lock()
        self.color_global = "Black"
        self.procesos = {i: Proceso(i) for i in range(3)}
        self.eventos = []  # historial en memoria de ESTA simulación (para el PDF)

    def solicitar_ticket(self, pid):
        with self.lock:
            p = self.procesos[pid]
            if p.status != "IDLE":
                return False, "El proceso ya tiene un tique."
            max_num = max(pr.numero for pr in self.procesos.values())
            p.numero = max_num + 1
            p.color = self.color_global
            p.status = "WAITING"
            return True, f"P{pid} obtuvo tique #{p.numero} ({p.color})"

    def intentar_entrar(self, pid):
        with self.lock:
            target = self.procesos[pid]
            if target.status != "WAITING":
                return False, "El proceso no está esperando."

            for proc in self.procesos.values():
                if proc.status == "CRITICAL":
                    return False, f"¡Sección Crítica ocupada por P{proc.id}! Exclusión Mutua activa."

            for proc in self.procesos.values():
                if proc.id == pid or proc.status != "WAITING":
                    continue
                if target.color == self.color_global and proc.color == self.color_global:
                    if proc.numero < target.numero:
                        return False, f"P{proc.id} tiene tique menor (#{proc.numero}). Debe esperar."
                    elif proc.numero == target.numero and proc.id < target.id:
                        return False, f"P{proc.id} tiene misma prioridad pero ID menor. Debe esperar."
                elif target.color == self.color_global and proc.color != self.color_global:
                    return False, f"P{proc.id} tiene prioridad por cambio de color."

            target.status = "CRITICAL"
            return True, f"P{pid} entró a la Sección Crítica."

    def liberar(self, pid):
        with self.lock:
            p = self.procesos[pid]
            if p.status != "CRITICAL":
                return False, "El proceso no está en la Sección Crítica."
            p.reset()
            hay_waiting = any(pr.status == "WAITING" for pr in self.procesos.values())
            if not hay_waiting:
                self.color_global = "White" if self.color_global == "Black" else "Black"
                msg = f"P{pid} salió. Color global → {self.color_global}"
            else:
                msg = f"P{pid} salió de la Sección Crítica."
            return True, msg

    def reset_estado(self):
        with self.lock:
            self.color_global = "Black"
            for proc in self.procesos.values():
                proc.reset()

    def to_dict(self):
        return {
            "color_global": self.color_global,
            "procesos": [p.to_dict() for p in self.procesos.values()],
        }


# ─────────────────────────────────────────────────────────
#  SIMULACIONES POR VISITANTE (en memoria del proceso)
#  Nota: válido para una sola instancia de Render. Si escalas a
#  varias instancias necesitarás Redis u otro almacén compartido.
# ─────────────────────────────────────────────────────────

simulaciones = {}
simulaciones_lock = Lock()


def get_estado():
    if "sim_id" not in session:
        session["sim_id"] = str(uuid.uuid4())
    sim_id = session["sim_id"]
    with simulaciones_lock:
        if sim_id not in simulaciones:
            simulaciones[sim_id] = BWBEstado()
        return sim_id, simulaciones[sim_id]


# ─────────────────────────────────────────────────────────
#  BASE DE DATOS (Neon — PostgreSQL)
#  Tablas: ubicaciones  +  eventos_mapa
# ─────────────────────────────────────────────────────────

def get_db_connection():
    """
    Retorna una conexión psycopg2 a Neon.
    Elimina 'channel_binding=require' de la URL para evitar
    conflictos con versiones de psycopg2 que no lo soportan.
    """
    if not DATABASE_URL:
        return None
    try:
        # Limpiar parámetro no soportado por psycopg2 < 3
        url = DATABASE_URL.replace("&channel_binding=require", "").replace(
            "?channel_binding=require&", "?"
        )
        return psycopg2.connect(url)
    except Exception as e:
        print(f"[DB] Error de conexión: {e}")
        return None


def init_db():
    """Crea las tablas ubicaciones y eventos_mapa si no existen."""
    conn = get_db_connection()
    if not conn:
        print("[DB] DATABASE_URL no configurada. La app funcionará sin guardar en BD.")
        return
    try:
        cur = conn.cursor()

        # Tabla 1: Ubicaciones (puntos del mapa)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ubicaciones (
                id          SERIAL PRIMARY KEY,
                nombre      VARCHAR(100)     NOT NULL,
                descripcion VARCHAR(255)     NULL,
                latitud     DOUBLE PRECISION NOT NULL,
                longitud    DOUBLE PRECISION NOT NULL,
                tipo        VARCHAR(50)      NULL
            )
        """)

        # Tabla 2: Eventos por ubicación (relaciona eventos con el mapa)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS eventos_mapa (
                id           SERIAL PRIMARY KEY,
                ubicacion_id INTEGER REFERENCES ubicaciones(id),
                sim_id       VARCHAR(64)  NOT NULL,
                fecha_hora   TIMESTAMP    NOT NULL,
                proceso_id   INTEGER      NULL,
                mensaje      VARCHAR(255) NOT NULL,
                resultado    VARCHAR(10)  NOT NULL,
                color_global VARCHAR(10)  NULL
            )
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_eventos_mapa_ubicacion
            ON eventos_mapa (ubicacion_id)
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_eventos_mapa_sim
            ON eventos_mapa (sim_id)
        """)

        conn.commit()
        cur.close()
        conn.close()
        print("[DB] Tablas 'ubicaciones' y 'eventos_mapa' verificadas/creadas correctamente.")
    except Exception as e:
        print(f"[DB] Error al inicializar tablas: {e}")


def registrar_evento_db(sim_id, mensaje, ok, proceso_id, color_global):
    """
    Inserta un evento en eventos_mapa.
    ubicacion_id = NULL cuando el evento no está asociado a un punto del mapa.
    """
    conn = get_db_connection()
    if not conn:
        return
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO eventos_mapa
                (ubicacion_id, sim_id, fecha_hora, proceso_id, mensaje, resultado, color_global)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (None, sim_id, datetime.now(), proceso_id,
             mensaje, "OK" if ok else "ERROR", color_global),
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"[DB] Error al insertar evento: {e}")


def registrar_evento(sim_id, estado, mensaje, ok, proceso_id=None):
    estado.eventos.append({
        "hora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "proceso_id": proceso_id,
        "mensaje": mensaje,
        "ok": ok,
    })
    registrar_evento_db(sim_id, mensaje, ok, proceso_id, estado.color_global)


# ─────────────────────────────────────────────────────────
#  RUTAS
# ─────────────────────────────────────────────────────────

@app.route("/")
def index():
    get_estado()
    return render_template("index.html")


@app.route("/api/estado")
def api_estado():
    sim_id, estado = get_estado()
    conn = get_db_connection()
    db_ok = conn is not None
    if conn:
        conn.close()
    return jsonify({
        **estado.to_dict(),
        "eventos": estado.eventos[-50:],
        "db_conectado": db_ok,
    })


@app.route("/api/solicitar/<int:pid>", methods=["POST"])
def api_solicitar(pid):
    sim_id, estado = get_estado()
    ok, msg = estado.solicitar_ticket(pid)
    registrar_evento(sim_id, estado, msg, ok, pid)
    return jsonify({"ok": ok, "mensaje": msg, "estado": estado.to_dict()})


@app.route("/api/entrar/<int:pid>", methods=["POST"])
def api_entrar(pid):
    sim_id, estado = get_estado()
    ok, msg = estado.intentar_entrar(pid)
    registrar_evento(sim_id, estado, msg, ok, pid)
    return jsonify({"ok": ok, "mensaje": msg, "estado": estado.to_dict()})


@app.route("/api/liberar/<int:pid>", methods=["POST"])
def api_liberar(pid):
    sim_id, estado = get_estado()
    ok, msg = estado.liberar(pid)
    registrar_evento(sim_id, estado, msg, ok, pid)
    return jsonify({"ok": ok, "mensaje": msg, "estado": estado.to_dict()})


@app.route("/api/reset", methods=["POST"])
def api_reset():
    sim_id, estado = get_estado()
    estado.reset_estado()
    registrar_evento(sim_id, estado, "Simulación reiniciada.", True)
    return jsonify({"ok": True, "estado": estado.to_dict()})


@app.route("/api/exportar-pdf")
def api_exportar_pdf():
    sim_id, estado = get_estado()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("Reporte de Simulación — Algoritmo Black-White Bakery", styles["Title"]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"Generado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles["Normal"]))
    story.append(Paragraph(f"Color global actual: {estado.color_global}", styles["Normal"]))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Estado Actual de los Procesos", styles["Heading2"]))
    data_estado = [["Proceso", "Estado", "Tique #", "Color"]]
    for proc in estado.procesos.values():
        data_estado.append([
            f"P{proc.id}", proc.status,
            str(proc.numero) if proc.numero else "-",
            proc.color if proc.color != "Ninguno" else "-",
        ])
    tabla_estado = Table(data_estado, hAlign="LEFT")
    tabla_estado.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    story.append(tabla_estado)
    story.append(Spacer(1, 16))

    story.append(Paragraph("Log de Eventos", styles["Heading2"]))
    data_log = [["Hora", "Proceso", "Mensaje", "Resultado"]]
    for ev in estado.eventos:
        data_log.append([
            ev["hora"].split(" ")[1],
            f"P{ev['proceso_id']}" if ev["proceso_id"] is not None else "-",
            ev["mensaje"],
            "OK" if ev["ok"] else "ERROR",
        ])

    if len(data_log) == 1:
        story.append(Paragraph("No hay eventos registrados todavía.", styles["Normal"]))
    else:
        tabla_log = Table(data_log, colWidths=[60, 50, 300, 55], hAlign="LEFT")
        tabla_log.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(tabla_log)

    doc.build(story)
    buffer.seek(0)

    nombre_archivo = f"reporte_bwb_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return send_file(buffer, as_attachment=True, download_name=nombre_archivo, mimetype="application/pdf")


init_db()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
