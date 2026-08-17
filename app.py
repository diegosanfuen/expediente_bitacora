import os
import sqlite3
import hashlib
import zipfile
import shutil
import csv
import io
import threading
import webbrowser
import time
from datetime import datetime
from pathlib import Path
import sys
from uuid import uuid4
from xml.sax.saxutils import escape as html_escape

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import textwrap
from flask import Flask, flash, redirect, render_template, request, send_from_directory, url_for
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from werkzeug.utils import secure_filename
from werkzeug.serving import make_server

# -----------------------------------------------------------------------------
# RUTAS DEL PROYECTO
# -----------------------------------------------------------------------------
# BASE_DIR es la carpeta de trabajo editable:
# - En desarrollo: carpeta donde está app.py.
# - En PyInstaller: carpeta donde está el .exe.
#
# RESOURCE_DIR es la carpeta donde están los recursos empaquetados:
# - En desarrollo: coincide con BASE_DIR.
# - En PyInstaller: suele ser _internal / sys._MEIPASS.
#
# Así mantenemos la base de datos en:
#   BASE_DIR / "data" / "bitacora.db"
# tal como pediste, y a la vez Flask encuentra templates/static al empaquetar.
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
else:
    APP_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = APP_DIR

BASE_DIR = APP_DIR

DB_PATH = APP_DIR / "data" / "bitacora.db"
UPLOAD_DIR = APP_DIR / "uploads"
PDF_DIR = APP_DIR / "generated_pdfs"
TEMPLATE_DIR = RESOURCE_DIR / "templates"
STATIC_DIR = RESOURCE_DIR / "static"
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "webp", "txt", "doc", "docx", "xls", "xlsx", "csv", "eml", "msg", "html", "htm"}

app = Flask(
    __name__,
    template_folder=str(TEMPLATE_DIR),
    static_folder=str(STATIC_DIR),
)
app.secret_key = "cambia-esta-clave-en-produccion"
app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)

# Categorías cerradas para que la bitácora sea consistente.
# Cada categoría tiene color principal y fondo suave asociado.
CATEGORIAS = {
    "Correo": {"color": "#2563eb", "bg": "#eff6ff", "icon": "✉️"},
    "Instrucción": {"color": "#16a34a", "bg": "#f0fdf4", "icon": "📋"},
    "Amenaza": {"color": "#dc2626", "bg": "#fef2f2", "icon": "⚠️"},
    "Reunión": {"color": "#7c3aed", "bg": "#f5f3ff", "icon": "👥"},
    "Crisis": {"color": "#ea580c", "bg": "#fff7ed", "icon": "🔥"},
    "Discusión": {"color": "#0891b2", "bg": "#ecfeff", "icon": "💬"},
}
DEFAULT_CAT = "Correo"


def preparar_directorios_base():
    """Asegura que existen las carpetas editables, tanto en desarrollo como en EXE."""
    (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)


def texto_pdf(valor):
    """Escapa texto de usuario para que ReportLab no falle con &, < o >."""
    return html_escape(str(valor or "")).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br/>")


def texto_tabla(valor):
    """Texto plano seguro para celdas de tablas PDF."""
    return str(valor or "")


def categoria_info(categoria):
    return CATEGORIAS.get(categoria or DEFAULT_CAT, CATEGORIAS[DEFAULT_CAT])


def validar_categoria(categoria):
    categoria = (categoria or "").strip()
    return categoria if categoria in CATEGORIAS else DEFAULT_CAT


@app.context_processor
def inject_categorias():
    return {"categorias": CATEGORIAS}


def get_conn():
    preparar_directorios_base()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Crea la base de datos si no existe."""
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS hechos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                hora TEXT,
                titulo TEXT NOT NULL,
                categoria TEXT,
                personas TEXT,
                lugar TEXT,
                descripcion TEXT NOT NULL,
                impacto TEXT,
                observaciones TEXT,
                etiquetas TEXT,
                creado_en TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS evidencias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hecho_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                original_name TEXT NOT NULL,
                nota TEXT,
                creado_en TEXT NOT NULL,
                FOREIGN KEY (hecho_id) REFERENCES hechos(id) ON DELETE CASCADE
            )
            """
        )
        conn.commit()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def sha256_file(path):
    """Calcula la huella SHA-256 de una evidencia para acreditar que no ha cambiado."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _zip_writestr(zf, arcname, contenido):
    """Escribe texto UTF-8 usando la máxima compresión DEFLATE."""
    if isinstance(contenido, str):
        contenido = contenido.encode("utf-8")
    zf.writestr(
        arcname,
        contenido,
        compress_type=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    )


def _zip_writefile(zf, path, arcname):
    """Añade un archivo al ZIP con DEFLATE nivel 9."""
    zf.write(
        path,
        arcname=arcname,
        compress_type=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    )


def _nombre_seguro_evidencia(nombre):
    """Devuelve un nombre portable y no vacío para usar dentro del ZIP."""
    nombre_seguro = secure_filename(Path(nombre or "evidencia").name)
    return nombre_seguro or "evidencia"


def extension_label(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "sin extensión"
    if ext in {"eml", "msg"}:
        return "correo exportado"
    if ext == "pdf":
        return "documento PDF"
    if ext in {"png", "jpg", "jpeg", "webp"}:
        return "imagen/captura"
    if ext in {"doc", "docx"}:
        return "documento Word"
    if ext in {"xls", "xlsx", "csv"}:
        return "hoja/datos"
    return ext.upper()


def localizar_archivo_generado_o_evidencia(filename):
    """Busca un archivo en las carpetas reales y antiguas usadas por la app.

    Esto evita el típico "Archivo no encontrado" al pasar de Flask normal a EXE:
    - evidencias nuevas: BASE_DIR/uploads
    - evidencias antiguas: BASE_DIR/static/uploads o RESOURCE_DIR/static/uploads
    - PDFs/ZIPs generados: BASE_DIR/generated_pdfs
    """
    nombre = Path(filename).name
    candidatos = [
        UPLOAD_DIR / nombre,
        BASE_DIR / "static" / "uploads" / nombre,
        RESOURCE_DIR / "static" / "uploads" / nombre,
        STATIC_DIR / "uploads" / nombre,
        PDF_DIR / nombre,
    ]
    for path in candidatos:
        try:
            if path.exists() and path.is_file():
                return path
        except OSError:
            pass
    return None


def fetch_hechos(orden="desc"):
    """Devuelve los hechos ordenados por fecha.

    orden="asc" se usa en la portada/inicio para que la lectura sea cronológica.
    orden="desc" se mantiene para listados donde interesa ver lo último primero.
    """
    direction = "ASC" if str(orden).lower() == "asc" else "DESC"
    id_direction = "ASC" if direction == "ASC" else "DESC"
    query = f"""
        SELECT h.*, COUNT(e.id) AS num_evidencias
        FROM hechos h
        LEFT JOIN evidencias e ON e.hecho_id = h.id
        GROUP BY h.id
        ORDER BY h.fecha {direction}, COALESCE(h.hora, '') {direction}, h.id {id_direction}
    """
    with get_conn() as conn:
        return conn.execute(query).fetchall()


def fetch_hecho(hecho_id):
    with get_conn() as conn:
        hecho = conn.execute("SELECT * FROM hechos WHERE id = ?", (hecho_id,)).fetchone()
        evidencias = conn.execute("SELECT * FROM evidencias WHERE hecho_id = ? ORDER BY id", (hecho_id,)).fetchall()
    return hecho, evidencias


def _wrap_html(text, width=72, max_chars=520):
    """Convierte texto largo en líneas HTML para mostrarlo dentro del cronograma."""
    text = (text or "").strip().replace("\r", " ").replace("\n", " ")
    if len(text) > max_chars:
        text = text[:max_chars].rstrip() + "…"
    return "<br>".join(textwrap.wrap(text, width=width)) if text else ""


def build_figures(modo_expediente=False):
    """Construye el cronograma Plotly alterno sin solapes.

    La tarjeta del gráfico queda como CABECERA: fecha, título completo,
    categoría, personas y evidencias. La descripción larga NO se dibuja en
    Plotly para evitar que las anotaciones se pisen; queda completa en la
    secuencia narrativa inferior.
    """
    hechos = fetch_hechos("asc")
    if not hechos:
        return None, None, None

    rows = []
    for h in hechos:
        fecha_hora = h["fecha"] + " " + (h["hora"] or "00:00")
        fecha_dt = pd.to_datetime(fecha_hora, errors="coerce")
        if pd.isna(fecha_dt):
            continue
        categoria = validar_categoria(h["categoria"])
        info = categoria_info(categoria)
        rows.append({
            "id": h["id"],
            "fecha_dt": fecha_dt,
            "fecha_txt": fecha_dt.strftime("%d/%m/%Y %H:%M") if h["hora"] else fecha_dt.strftime("%d/%m/%Y"),
            "titulo": h["titulo"] or "Sin título",
            "categoria": categoria,
            "personas": h["personas"] or "",
            "lugar": h["lugar"] or "",
            "descripcion": h["descripcion"] or "",
            "impacto": h["impacto"] or "",
            "evidencias": int(h["num_evidencias"] or 0),
            "color": info["color"],
            "bg": info["bg"],
            "icon": info["icon"],
        })

    df = pd.DataFrame(rows).sort_values("fecha_dt").reset_index(drop=True)
    if df.empty:
        return None, None, None

    n = len(df)
    df["orden"] = range(1, n + 1)

    # Separación vertical amplia y fija: las tarjetas son cabeceras cortas,
    # por lo que esta distancia evita solapes incluso con muchos hechos.
    paso_y = 2.0
    ys = [(n - i) * paso_y for i in range(n)]
    df["y"] = ys

    fig_crono = go.Figure()

    # Línea central.
    fig_crono.add_trace(go.Scatter(
        x=[0] * n,
        y=ys,
        mode="lines",
        line=dict(color="#CBD5E1", width=5),
        hoverinfo="skip",
        showlegend=False,
    ))

    # Puntos numerados.
    fig_crono.add_trace(go.Scatter(
        x=[0] * n,
        y=ys,
        mode="markers+text",
        marker=dict(
            size=24,
            color=df["color"].tolist(),
            line=dict(color="white", width=3),
        ),
        text=df["orden"].astype(str),
        textfont=dict(color="white", size=11),
        textposition="middle center",
        hoverinfo="skip",
        showlegend=False,
    ))

    def wrap_title(value, width=38):
        value = str(value or "Sin título").strip()
        return "<br>".join(textwrap.wrap(value, width=width, break_long_words=False, break_on_hyphens=False)) or "Sin título"

    def short_people(value, max_chars=72):
        value = str(value or "").strip()
        if not value:
            return ""
        if len(value) > max_chars:
            return value[:max_chars].rstrip() + "…"
        return value

    for i, r in df.iterrows():
        y = float(r["y"])
        lado = -1 if i % 2 == 0 else 1
        x_card = 0.58 * lado
        color = r["color"]
        bg = r["bg"]
        titulo = wrap_title(r["titulo"], width=40)
        personas_val = short_people(r["personas"])
        personas = f"<br><span style='font-size:11px'><b>Personas:</b> {personas_val}</span>" if personas_val else ""
        evidencias = f"<br><span style='font-size:11px'><b>Evidencias:</b> {int(r['evidencias'])}</span>" if int(r["evidencias"]) else ""

        fig_crono.add_annotation(
            x=x_card,
            y=y,
            text=(
                f"<b>{r['fecha_txt']}</b><br>"
                f"<span style='font-size:14px'><b>{titulo}</b></span><br>"
                f"<span style='color:{color}; font-size:12px'><b>{r['icon']} {r['categoria']}</b></span>"
                f"{personas}{evidencias}"
            ),
            showarrow=True,
            arrowhead=2,
            arrowwidth=1.2,
            arrowcolor=color,
            ax=-38 * lado,
            ay=0,
            bgcolor=bg,
            bordercolor=color,
            borderwidth=1.4,
            borderpad=9,
            align="left",
            font=dict(size=12, color="#0F172A"),
        )

    # Altura real en píxeles. Importante: no usar default_height="100%".
    altura = max(760, 170 * n + 160)

    fig_crono.update_layout(
        title=dict(
            text="Cronología secuencial de hechos",
            x=0.5,
            font=dict(size=22, color="#0F172A"),
        ),
        autosize=True,
        height=altura,
        template="plotly_white",
        showlegend=False,
        margin=dict(l=28, r=28, t=82, b=70),
        xaxis=dict(visible=False, range=[-1.05, 1.05], fixedrange=True),
        yaxis=dict(visible=False, range=[min(ys) - 1.2, max(ys) + 1.2], fixedrange=True),
        plot_bgcolor="white",
        paper_bgcolor="white",
    )

    fig_crono.add_annotation(
        x=0.5,
        y=-0.03,
        xref="paper",
        yref="paper",
        text="Resumen cronológico. El desarrollo completo queda en la secuencia narrativa inferior.",
        showarrow=False,
        font=dict(size=12, color="#64748B"),
    )

    counts = df.groupby("categoria").size().reset_index(name="hechos").sort_values("hechos", ascending=True)
    colors_map = {cat: categoria_info(cat)["color"] for cat in CATEGORIAS}
    fig_resumen = px.bar(
        counts,
        x="hechos",
        y="categoria",
        orientation="h",
        title="Resumen auxiliar por categoría",
        color="categoria",
        color_discrete_map=colors_map,
    )
    fig_resumen.update_layout(height=max(360, 42 * len(counts) + 150), margin=dict(l=20, r=20, t=60, b=40), showlegend=False)

    cards = []
    for _, r in df.iterrows():
        personas = f"<div><strong>Personas:</strong> {r['personas']}</div>" if r["personas"] else ""
        lugar = f"<div><strong>Lugar:</strong> {r['lugar']}</div>" if r["lugar"] else ""
        impacto = f"<p><strong>Impacto:</strong><br>{(r['impacto'] or '').replace(chr(10), '<br>')}</p>" if r["impacto"] else ""
        descripcion = (r["descripcion"] or "").replace(chr(10), "<br>")

        if modo_expediente:
            card = f"""
            <section id="hecho-{int(r['id'])}" class="seq-item ficha-expediente" style="border-color:{r['color']}; background:{r['bg']}">
              <header class="seq-summary">
                <span class="seq-num" style="background:{r['color']}">{int(r['orden'])}</span>
                <span class="seq-main">
                  <strong>{r['fecha_txt']} — {r['titulo']}</strong>
                  <small><span class="cat-pill" style="color:{r['color']}; border-color:{r['color']}; background:#fff">{r['icon']} {r['categoria']}</span> · evidencias: {int(r['evidencias'])}</small>
                </span>
              </header>
              <div class="seq-body" style="background:#ffffffcc">
                <div class="seq-meta">
                  {personas}
                  {lugar}
                </div>
                <p>{descripcion}</p>
                {impacto}
              </div>
            </section>
            """
        else:
            detalle_url = url_for("detalle", hecho_id=int(r["id"]))
            card = f"""
            <details id="hecho-{int(r['id'])}" class="seq-item" style="border-color:{r['color']}; background:{r['bg']}">
              <summary>
                <span class="seq-num" style="background:{r['color']}">{int(r['orden'])}</span>
                <span class="seq-main">
                  <strong>{r['fecha_txt']} — {r['titulo']}</strong>
                  <small><span class="cat-pill" style="color:{r['color']}; border-color:{r['color']}; background:#fff">{r['icon']} {r['categoria']}</span> · evidencias: {int(r['evidencias'])}</small>
                </span>
              </summary>
              <div class="seq-body" style="background:#ffffffcc">
                <div class="seq-meta">
                  {personas}
                  {lugar}
                </div>
                <p>{descripcion}</p>
                {impacto}
                <a class="button small secondary" href="{detalle_url}">Ver ficha del hecho</a>
              </div>
            </details>
            """
        cards.append(card)
    secuencia_html = "<div class='sequence-list'>" + "\n".join(cards) + "</div>"

    return fig_crono, fig_resumen, secuencia_html

def make_timeline_html():
    fig_crono, fig_resumen, secuencia_html = build_figures()
    if fig_crono is None:
        empty = "<p class='muted'>Todavía no hay hechos para representar.</p>"
        return empty, empty, ""
    return (
        fig_crono.to_html(
            full_html=False,
            include_plotlyjs="cdn",
            config={"displaylogo": False, "responsive": True, "toImageButtonOptions": {"filename": "cronograma_narrativo_bitacora"}},
            default_width="100%",
            default_height=f"{int(fig_crono.layout.height)}px",
        ),
        fig_resumen.to_html(full_html=False, include_plotlyjs=False, config={"displaylogo": False, "responsive": True}, default_width="100%") if fig_resumen else "",
        secuencia_html or "",
    )

def write_timeline_html_file(filename=None):
    """Genera un HTML autónomo del cronograma + secuencia narrativa para anexarlo al expediente."""
    preparar_directorios_base()
    fig_crono, _, secuencia_html = build_figures(modo_expediente=True)
    if fig_crono is None:
        return None
    filename = filename or f"cronograma_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
    path = PDF_DIR / filename
    plot_html = fig_crono.to_html(
        full_html=False,
        include_plotlyjs="cdn",
        config={"displaylogo": False, "responsive": True, "toImageButtonOptions": {"filename": "cronograma_narrativo_bitacora"}},
        default_width="100%",
        default_height=f"{int(fig_crono.layout.height)}px",
    )
    styles = """
    <style>
      body{margin:0;font-family:Segoe UI,Roboto,Arial,sans-serif;background:#f8fafc;color:#0f172a}
      main{max-width:1180px;margin:0 auto;padding:24px}
      h1{text-align:center;margin:8px 0 4px}.muted{text-align:center;color:#64748b}
      .chart{width:100%;overflow:hidden;background:#fff;border:1px solid #d7dee8;border-radius:16px;padding:8px}
      .sequence-list{display:grid;gap:10px;margin:20px 0 40px}.seq-item{border:1px solid #d7dee8;border-radius:14px;overflow:hidden}.seq-item summary,.seq-summary{cursor:pointer;display:flex;gap:12px;align-items:center;padding:12px 14px}.ficha-expediente .seq-summary{cursor:default}.seq-num{min-width:34px;height:34px;border-radius:999px;color:#fff;display:inline-flex;align-items:center;justify-content:center;font-weight:800}.seq-main{display:flex;flex-direction:column;gap:4px}.seq-main small{color:#64748b}.seq-body{border-top:1px solid #d7dee8;padding:14px 16px;line-height:1.55}.seq-meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px;margin-bottom:10px;color:#64748b}.cat-pill{display:inline-block;border:1px solid;border-radius:999px;padding:3px 8px;font-weight:700}.button{display:inline-block;margin-top:8px;text-decoration:none;border:1px solid #cbd5e1;border-radius:10px;padding:7px 10px;color:#0f172a;background:#fff;font-weight:700}.button:hover{background:#f1f5f9}.js-plotly-plot,.plot-container,.svg-container{max-width:100%!important}
    </style>
    """
    html = f"""<!doctype html>
<html lang="es">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Cronograma de hechos</title>{styles}</head>
<body><main><h1>Cronograma de hechos</h1><p class="muted">Cronología secuencial generada desde la bitácora.</p><div class="chart">{plot_html}</div><h2>Secuencia narrativa</h2>{secuencia_html}</main></body></html>"""
    path.write_text(html, encoding="utf-8")
    return filename


def generate_pdf():
    preparar_directorios_base()
    hechos = fetch_hechos("asc")
    filename = f"bitacora_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    pdf_path = PDF_DIR / filename

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CenterSmall", parent=styles["Normal"], alignment=TA_CENTER, fontSize=9))
    styles.add(ParagraphStyle(name="HechoTitle", parent=styles["Heading2"], textColor=colors.HexColor("#23395d")))
    normal = styles["Normal"]
    table_cell = ParagraphStyle(
        name="TableCellWrap",
        parent=styles["Normal"],
        fontSize=7,
        leading=8.5,
        wordWrap="CJK",
        splitLongWords=1,
    )
    table_cell_bold = ParagraphStyle(
        name="TableCellWrapBold",
        parent=table_cell,
        fontName="Helvetica-Bold",
    )

    def cell(valor, bold=False):
        """Celda PDF con wrapping real, evita que nombres largos o hashes salgan del cuadro."""
        return Paragraph(texto_pdf(valor), table_cell_bold if bold else table_cell)

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=1.7 * cm,
        leftMargin=1.7 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title="Bitácora documentada",
    )

    story = []
    story.append(Paragraph("BITÁCORA DOCUMENTADA DE HECHOS", styles["Title"]))
    story.append(Paragraph(f"Generado el {datetime.now().strftime('%d/%m/%Y %H:%M')}", styles["CenterSmall"]))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("Objeto", styles["Heading2"]))
    story.append(Paragraph(
        "Este documento recoge de forma cronológica los hechos introducidos en la aplicación, "
        "junto con sus observaciones y las evidencias asociadas. Se deja espacio final para firma.",
        normal,
    ))
    story.append(Spacer(1, 0.5 * cm))

    resumen = [[cell("Total de hechos", True), cell(str(len(hechos)))], [cell("Total de evidencias", True), cell(str(sum(h["num_evidencias"] for h in hechos)))]]
    table = Table(resumen, colWidths=[7 * cm, 7 * cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef3f8")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(table)
    story.append(PageBreak())

    for idx, h in enumerate(hechos, start=1):
        hecho, evidencias = fetch_hecho(h["id"])
        story.append(Paragraph(texto_pdf(f"{idx}. {hecho['titulo']}"), styles["HechoTitle"]))
        meta = [
            [cell("Fecha", True), cell(hecho["fecha"] or "")],
            [cell("Hora", True), cell(hecho["hora"] or "")],
            [cell("Categoría", True), cell(hecho["categoria"] or "")],
            [cell("Personas", True), cell(hecho["personas"] or "")],
            [cell("Lugar", True), cell(hecho["lugar"] or "")],
            [cell("Etiquetas", True), cell(hecho["etiquetas"] or "")],
        ]
        t = Table(meta, colWidths=[3.2 * cm, 12 * cm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f2f2f2")),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.25 * cm))
        story.append(Paragraph("Descripción", styles["Heading3"]))
        story.append(Paragraph(texto_pdf(hecho["descripcion"]), normal))
        if hecho["impacto"]:
            story.append(Paragraph("Impacto", styles["Heading3"]))
            story.append(Paragraph(texto_pdf(hecho["impacto"]), normal))
        if hecho["observaciones"]:
            story.append(Paragraph("Observaciones", styles["Heading3"]))
            story.append(Paragraph(texto_pdf(hecho["observaciones"]), normal))
        story.append(Paragraph("Evidencias asociadas", styles["Heading3"]))
        if evidencias:
            ev_data = [[cell("Anexo", True), cell("Archivo", True), cell("Tipo", True), cell("Huella SHA-256", True), cell("Nota", True)]]
            for n_ev, ev in enumerate(evidencias, start=1):
                ev_path = UPLOAD_DIR / ev["filename"]
                huella = sha256_file(ev_path)[:16] + "..." if ev_path.exists() else "archivo no encontrado"
                ev_data.append([cell(f"{idx}.{n_ev}"), cell(ev["original_name"]), cell(extension_label(ev["original_name"])), cell(huella), cell(ev["nota"] or "")])
        else:
            ev_data = [[cell("Anexo", True), cell("Archivo", True), cell("Tipo", True), cell("Huella SHA-256", True), cell("Nota", True)], [cell("-"), cell("Sin evidencias adjuntas"), cell(""), cell(""), cell("")]]
        ev_table = Table(ev_data, colWidths=[1.5 * cm, 4.2 * cm, 3 * cm, 3.5 * cm, 3 * cm], repeatRows=1)
        ev_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef3f8")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 4),
            ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
        ]))
        story.append(ev_table)
        story.append(Spacer(1, 0.6 * cm))

    story.append(PageBreak())
    story.append(Paragraph("Índice de anexos/evidencias", styles["Heading2"]))
    story.append(Paragraph(
        "Los archivos no se incrustan físicamente dentro de este PDF. Quedan referenciados como anexos del expediente "
        "y se acompañan en la carpeta de evidencias o en el ZIP de expediente. La huella SHA-256 permite comprobar "
        "que cada archivo conserva su integridad.",
        normal,
    ))
    story.append(Spacer(1, 0.3 * cm))
    anexos = [[cell("Hecho", True), cell("Fecha", True), cell("Archivo", True), cell("Tipo", True), cell("SHA-256", True)]]
    for h in hechos:
        hecho, evidencias = fetch_hecho(h["id"])
        for ev in evidencias:
            ev_path = UPLOAD_DIR / ev["filename"]
            anexos.append([
                cell(hecho["titulo"]),
                cell(hecho["fecha"]),
                cell(ev["original_name"]),
                cell(extension_label(ev["original_name"])),
                cell(sha256_file(ev_path) if ev_path.exists() else "archivo no encontrado"),
            ])
    if len(anexos) == 1:
        anexos.append([cell("-"), cell("-"), cell("Sin evidencias"), cell(""), cell("")])
    an_table = Table(anexos, colWidths=[4 * cm, 2.2 * cm, 4 * cm, 2.8 * cm, 3.2 * cm], repeatRows=1)
    an_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#23395d")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(an_table)

    story.append(PageBreak())
    story.append(Paragraph("Firma", styles["Heading2"]))
    story.append(Paragraph("Declaro que esta bitácora refleja los hechos documentados a la fecha de generación.", normal))
    story.append(Spacer(1, 2.2 * cm))
    firma = Table([
        ["Firma", "Fecha"],
        ["", ""],
    ], colWidths=[8 * cm, 6 * cm], rowHeights=[0.8 * cm, 2.2 * cm])
    firma.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f2f2f2")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(firma)

    doc.build(story)
    return filename


@app.route("/")
def index():
    # En inicio se muestran de más antiguo a más reciente para seguir la secuencia temporal.
    return render_template("index.html", hechos=fetch_hechos("asc"))


@app.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    if request.method == "POST":
        data = request.form
        with get_conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO hechos(fecha, hora, titulo, categoria, personas, lugar, descripcion, impacto, observaciones, etiquetas, creado_en)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data.get("fecha"), data.get("hora"), data.get("titulo"), validar_categoria(data.get("categoria")),
                    data.get("personas"), data.get("lugar"), data.get("descripcion"), data.get("impacto"),
                    data.get("observaciones"), data.get("etiquetas"), datetime.now().isoformat(timespec="seconds"),
                ),
            )
            hecho_id = cur.lastrowid
            files = request.files.getlist("evidencias")
            nota = data.get("nota_evidencia", "")
            for file in files:
                if file and file.filename and allowed_file(file.filename):
                    original = secure_filename(file.filename)
                    stored = f"{uuid4().hex}_{original}"
                    file.save(UPLOAD_DIR / stored)
                    conn.execute(
                        "INSERT INTO evidencias(hecho_id, filename, original_name, nota, creado_en) VALUES (?, ?, ?, ?, ?)",
                        (hecho_id, stored, original, nota, datetime.now().isoformat(timespec="seconds")),
                    )
            conn.commit()
        flash("Hecho guardado correctamente.")
        return redirect(url_for("index"))
    return render_template("form.html", hecho=None)


@app.route("/hecho/<int:hecho_id>")
def detalle(hecho_id):
    hecho, evidencias = fetch_hecho(hecho_id)
    if not hecho:
        flash("No se ha encontrado el hecho.")
        return redirect(url_for("index"))
    return render_template("detalle.html", hecho=hecho, evidencias=evidencias)


@app.route("/hecho/<int:hecho_id>/editar", methods=["GET", "POST"])
def editar(hecho_id):
    hecho, evidencias = fetch_hecho(hecho_id)
    if not hecho:
        flash("No se ha encontrado el hecho.")
        return redirect(url_for("index"))
    if request.method == "POST":
        data = request.form
        with get_conn() as conn:
            conn.execute(
                """
                UPDATE hechos SET fecha=?, hora=?, titulo=?, categoria=?, personas=?, lugar=?, descripcion=?, impacto=?, observaciones=?, etiquetas=?
                WHERE id=?
                """,
                (data.get("fecha"), data.get("hora"), data.get("titulo"), validar_categoria(data.get("categoria")), data.get("personas"), data.get("lugar"), data.get("descripcion"), data.get("impacto"), data.get("observaciones"), data.get("etiquetas"), hecho_id),
            )
            nota = data.get("nota_evidencia", "")
            for file in request.files.getlist("evidencias"):
                if file and file.filename and allowed_file(file.filename):
                    original = secure_filename(file.filename)
                    stored = f"{uuid4().hex}_{original}"
                    file.save(UPLOAD_DIR / stored)
                    conn.execute(
                        "INSERT INTO evidencias(hecho_id, filename, original_name, nota, creado_en) VALUES (?, ?, ?, ?, ?)",
                        (hecho_id, stored, original, nota, datetime.now().isoformat(timespec="seconds")),
                    )
            conn.commit()
        flash("Hecho actualizado.")
        return redirect(url_for("detalle", hecho_id=hecho_id))
    return render_template("form.html", hecho=hecho, evidencias=evidencias)


@app.route("/hecho/<int:hecho_id>/borrar", methods=["POST"])
def borrar_hecho(hecho_id):
    _, evidencias = fetch_hecho(hecho_id)
    with get_conn() as conn:
        conn.execute("DELETE FROM hechos WHERE id=?", (hecho_id,))
        conn.commit()
    for ev in evidencias:
        try:
            os.remove(UPLOAD_DIR / ev["filename"])
        except FileNotFoundError:
            pass
    flash("Hecho eliminado.")
    return redirect(url_for("index"))


@app.route("/evidencia/<int:evidencia_id>/borrar", methods=["POST"])
def borrar_evidencia(evidencia_id):
    with get_conn() as conn:
        ev = conn.execute("SELECT * FROM evidencias WHERE id=?", (evidencia_id,)).fetchone()
        if ev:
            conn.execute("DELETE FROM evidencias WHERE id=?", (evidencia_id,))
            conn.commit()
            try:
                os.remove(UPLOAD_DIR / ev["filename"])
            except FileNotFoundError:
                pass
            flash("Evidencia eliminada.")
            return redirect(url_for("detalle", hecho_id=ev["hecho_id"]))
    return redirect(url_for("index"))


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    """Sirve evidencias subidas y conserva compatibilidad con rutas antiguas."""
    path = localizar_archivo_generado_o_evidencia(filename)
    if path:
        return send_from_directory(path.parent, path.name, as_attachment=False)
    return (
        f"Archivo no encontrado: {filename}. "
        f"Buscado en uploads, static/uploads y generated_pdfs.",
        404,
    )



@app.route("/generated_pdfs/<path:filename>")
def generated_pdf_file(filename):
    path = localizar_archivo_generado_o_evidencia(filename)
    if path:
        return send_from_directory(path.parent, path.name, as_attachment=False)
    return f"Archivo generado no encontrado: {filename}", 404



@app.route("/graficos")
def graficos():
    crono_html, linea_html, secuencia_html = make_timeline_html()
    return render_template("graficos.html", crono_html=crono_html, linea_html=linea_html, secuencia_html=secuencia_html)


@app.route("/exportar_cronograma_html")
def exportar_cronograma_html():
    filename = write_timeline_html_file()
    if not filename:
        flash("No hay datos para exportar.")
        return redirect(url_for("graficos"))
    return send_from_directory(PDF_DIR, filename, as_attachment=True)


@app.route("/exportar_expediente_zip")
def exportar_expediente_zip():
    pdf_filename = generate_pdf()
    zip_filename = f"expediente_bitacora_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    zip_path = PDF_DIR / zip_filename
    timeline_filename = write_timeline_html_file(f"cronograma_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html")

    # La numeración pública es la posición cronológica mostrada en el PDF,
    # no el identificador interno autoincremental de la base de datos.
    hechos = fetch_hechos("asc")
    numero_publico = {int(hecho["id"]): n for n, hecho in enumerate(hechos, start=1)}

    # Una misma evidencia puede acreditar varios hechos, pero sus bytes se
    # guardarán una sola vez por SHA-256.
    anexos = []
    for hecho in hechos:
        hecho_id = int(hecho["id"])
        numero_hecho = numero_publico[hecho_id]
        _, evidencias = fetch_hecho(hecho_id)
        for numero_evidencia, ev in enumerate(evidencias, start=1):
            ev_path = localizar_archivo_generado_o_evidencia(ev["filename"])
            huella = sha256_file(ev_path) if ev_path else ""
            anexos.append({
                "hecho": numero_hecho,
                "anexo": f"{numero_hecho}.{numero_evidencia}",
                "titulo": hecho["titulo"] or "",
                "fecha": hecho["fecha"] or "",
                "original_name": ev["original_name"] or ev["filename"],
                "nota": ev["nota"] or "",
                "path": ev_path,
                "sha256": huella,
            })

    with zipfile.ZipFile(
        zip_path,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
        allowZip64=True,
        strict_timestamps=False,
    ) as zf:
        _zip_writefile(zf, PDF_DIR / pdf_filename, pdf_filename)
        if timeline_filename:
            _zip_writefile(zf, PDF_DIR / timeline_filename, f"cronograma/{timeline_filename}")

        # Deduplicación real por contenido. La huella completa es la clave.
        archivos_por_huella = {}
        for anexo in anexos:
            if not anexo["path"] or not anexo["sha256"]:
                continue
            huella = anexo["sha256"]
            if huella not in archivos_por_huella:
                nombre = _nombre_seguro_evidencia(anexo["original_name"])
                arcname = f"evidencias/archivos/{huella[:16]}_{nombre}"
                archivos_por_huella[huella] = arcname
                _zip_writefile(zf, anexo["path"], arcname)
            anexo["arcname"] = archivos_por_huella[huella]

        # Manifiesto interoperable para verificar automáticamente la relación
        # entre anexo, hecho público, huella y copia física única.
        csv_buffer = io.StringIO(newline="")
        writer = csv.writer(csv_buffer)
        writer.writerow([
            "anexo", "hecho", "fecha", "titulo", "archivo_original",
            "sha256", "archivo_en_zip", "nota", "estado",
        ])
        for anexo in anexos:
            writer.writerow([
                anexo["anexo"], anexo["hecho"], anexo["fecha"], anexo["titulo"],
                anexo["original_name"], anexo["sha256"], anexo.get("arcname", ""),
                anexo["nota"], "OK" if anexo.get("arcname") else "ARCHIVO NO ENCONTRADO",
            ])
        _zip_writestr(zf, "evidencias/MANIFIESTO.csv", "\ufeff" + csv_buffer.getvalue())

        estilo_indice = """
        <style>
        body{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#172033}
        table{border-collapse:collapse;width:100%;font-size:13px}
        th,td{border:1px solid #cbd5e1;padding:7px;vertical-align:top}
        th{background:#23395d;color:white;position:sticky;top:0}
        tr:nth-child(even){background:#f8fafc}code{font-size:11px;word-break:break-all}
        a{color:#1d4ed8;font-weight:600}
        </style>
        """

        # Índice general con enlaces relativos a cada contenido físico único.
        filas_generales = []
        for anexo in anexos:
            if anexo.get("arcname"):
                href = anexo["arcname"].removeprefix("evidencias/")
                enlace = f'<a href="{html_escape(href)}">Abrir evidencia</a>'
            else:
                enlace = '<strong style="color:#b91c1c">Archivo no encontrado</strong>'
            filas_generales.append(
                "<tr>"
                f"<td>{html_escape(anexo['anexo'])}</td>"
                f"<td>{html_escape(anexo['fecha'])}</td>"
                f"<td>{html_escape(anexo['titulo'])}</td>"
                f"<td>{html_escape(anexo['original_name'])}</td>"
                f"<td><code>{html_escape(anexo['sha256'])}</code></td>"
                f"<td>{enlace}</td>"
                "</tr>"
            )
        indice_general = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
        <title>Índice de evidencias</title>{estilo_indice}</head><body>
        <h1>Índice de evidencias</h1>
        <p>La numeración coincide con el PDF. Los contenidos idénticos se almacenan una sola vez y pueden estar vinculados desde varios anexos.</p>
        <table><thead><tr><th>Anexo</th><th>Fecha</th><th>Hecho</th><th>Archivo original</th><th>SHA-256</th><th>Acceso</th></tr></thead>
        <tbody>{''.join(filas_generales)}</tbody></table></body></html>"""
        _zip_writestr(zf, "evidencias/indice_evidencias.html", indice_general)

        # Las carpetas usan el número público del PDF y contienen índices
        # ligeros. No se usan enlaces simbólicos, incompatibles con muchos ZIP.
        anexos_por_hecho = {}
        for anexo in anexos:
            anexos_por_hecho.setdefault(anexo["hecho"], []).append(anexo)
        for hecho in hechos:
            n_hecho = numero_publico[int(hecho["id"])]
            filas = []
            for anexo in anexos_por_hecho.get(n_hecho, []):
                if anexo.get("arcname"):
                    destino = "../" + anexo["arcname"].removeprefix("evidencias/")
                    acceso = f'<a href="{html_escape(destino)}">Abrir evidencia</a>'
                else:
                    acceso = '<strong style="color:#b91c1c">Archivo no encontrado</strong>'
                filas.append(
                    "<tr>"
                    f"<td>{html_escape(anexo['anexo'])}</td>"
                    f"<td>{html_escape(anexo['original_name'])}</td>"
                    f"<td><code>{html_escape(anexo['sha256'])}</code></td>"
                    f"<td>{acceso}</td>"
                    "</tr>"
                )
            cuerpo = "".join(filas) or '<tr><td colspan="4">Sin evidencias asociadas.</td></tr>'
            indice_hecho = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
            <title>Hecho {n_hecho}</title>{estilo_indice}</head><body>
            <p><a href="../indice_evidencias.html">← Índice general</a></p>
            <h1>Hecho {n_hecho}: {html_escape(hecho['titulo'] or '')}</h1>
            <table><thead><tr><th>Anexo</th><th>Archivo original</th><th>SHA-256</th><th>Acceso</th></tr></thead>
            <tbody>{cuerpo}</tbody></table></body></html>"""
            _zip_writestr(zf, f"evidencias/hecho_{n_hecho}/index.html", indice_hecho)

        leeme = f"""EXPEDIENTE DE BITÁCORA

Contenido:
- {pdf_filename}: bitácora firmable.
- cronograma/: cronograma HTML.
- evidencias/indice_evidencias.html: índice general con enlaces.
- evidencias/hecho_N/index.html: evidencias asociadas a cada número público del PDF.
- evidencias/archivos/: una sola copia física de cada contenido distinto.
- evidencias/MANIFIESTO.csv: correspondencia entre anexos, hechos, huellas y archivos.

Política de integridad y deduplicación:
Los archivos se identifican por su huella SHA-256. Si una misma evidencia acredita varios hechos,
se almacena una sola vez y se referencia mediante enlaces e índices. La numeración hecho_N coincide
con la numeración cronológica visible en el PDF, no con los identificadores internos de la base de datos.

Resumen: {len(anexos)} referencias de anexo y {len(archivos_por_huella)} contenidos físicos únicos.
"""
        _zip_writestr(zf, "LEEME.txt", leeme)
    return send_from_directory(PDF_DIR, zip_filename, as_attachment=True)


@app.route("/generar_pdf")
def generar_pdf_route():
    filename = generate_pdf()
    return send_from_directory(PDF_DIR, filename, as_attachment=True)


@app.route("/pdf/<path:filename>")
def descargar_pdf(filename):
    path = localizar_archivo_generado_o_evidencia(filename)
    if path:
        return send_from_directory(path.parent, path.name, as_attachment=True)
    return f"PDF no encontrado: {filename}", 404



@app.route("/ver_pdf/<path:filename>")
def ver_pdf(filename):
    path = localizar_archivo_generado_o_evidencia(filename)
    if path:
        return send_from_directory(path.parent, path.name, as_attachment=False)
    return f"PDF no encontrado: {filename}", 404



def preparar_entorno():
    """Crea las carpetas editables y prepara la base de datos junto al ejecutable."""
    (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)

    # Si la app va empaquetada y existe una BD inicial dentro de _internal/data,
    # la copiamos una sola vez a la carpeta editable BASE_DIR/data.
    db_inicial = RESOURCE_DIR / "data" / "bitacora.db"
    if not DB_PATH.exists() and db_inicial.exists() and db_inicial.resolve() != DB_PATH.resolve():
        shutil.copy2(db_inicial, DB_PATH)

    init_db()


class FlaskServer(threading.Thread):
    def __init__(self, app, host="127.0.0.1", port=5057):
        super().__init__(daemon=True)
        self.host = host
        self.port = port
        self.server = make_server(self.host, self.port, app)
        self.ctx = app.app_context()
        self.ctx.push()

    @property
    def url(self):
        return f"http://{self.host}:{self.port}"

    def run(self):
        self.server.serve_forever()

    def stop(self):
        self.server.shutdown()

def cierre_ordenado(window=None):
    """Cierre duro y limpio como en el TPV."""
    try:
        if window is not None:
            window.destroy()
    except Exception:
        pass
    os._exit(0)


def ejecutar_bitacora():
    """Arranca la bitácora igual que el TPV: pywebview/WebView2 o navegador normal.

    - TPV_USE_BROWSER=1 fuerza navegador normal.
    - En pywebview se habilitan descargas para PDF/ZIP.
    - Si WebView2/pywebview falla, se abre el navegador estándar.
    """

    preparar_entorno()
    url_bitacora = "http://127.0.0.1:5057"

    @app.route("/salir", methods=["POST", "GET"])
    def salir():
        cierre_ordenado()

    def arrancar_flask():
        app.run(
            host="127.0.0.1",
            port=5057,
            debug=False,
            use_reloader=False,
        )

    def abrir_navegador_estandar():
        time.sleep(1)
        webbrowser.open(url_bitacora)

    usar_navegador_estandar = os.getenv("TPV_USE_BROWSER", "N").strip().upper() in {
        "S", "SI", "SÍ", "Y", "YES", "TRUE", "1"
    }

    if usar_navegador_estandar:
        threading.Thread(target=abrir_navegador_estandar, daemon=True).start()
        arrancar_flask()
        return

    try:
        import webview
    except Exception as exc:
        print(
            f"[PYWEBVIEW] No se pudo cargar pywebview/WebView2 ({exc}). "
            "Se abre navegador estándar."
        )
        threading.Thread(target=abrir_navegador_estandar, daemon=True).start()
        arrancar_flask()
        return

    class ApiBitacora:
        def cerrar(self):
            window = None
            try:
                if webview.windows:
                    window = webview.windows[0]
            except Exception:
                window = None
            cierre_ordenado(window=window)

    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
    except Exception:
        pass

    threading.Thread(target=arrancar_flask, daemon=True).start()
    time.sleep(1)

    try:
        webview.create_window(
            "Bitácora de Expedientes",
            url_bitacora,
            js_api=ApiBitacora(),
            width=1700,
            height=1000,
            resizable=True,
        )
        webview.start(gui="edgechromium", debug=False)
    except Exception as exc:
        print(f"[PYWEBVIEW] Falló WebView2 ({exc}). Se abre navegador estándar.")
        webbrowser.open(url_bitacora)
        arrancar_flask()


if __name__ == "__main__":
    ejecutar_bitacora()
