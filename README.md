# 📖 Bitácora Documental

> Aplicación de escritorio desarrollada en **Python + Flask + SQLite** para la documentación estructurada de hechos, gestión de evidencias y generación de expedientes documentales.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-3.x-black.svg)
![SQLite](https://img.shields.io/badge/SQLite-Database-blue.svg)
![Plotly](https://img.shields.io/badge/Plotly-Interactive-green.svg)
![ReportLab](https://img.shields.io/badge/PDF-ReportLab-red.svg)

---

# Descripción

Bitácora Documental permite registrar cronológicamente hechos relevantes junto con sus evidencias documentales, generando posteriormente expedientes completos preparados para su revisión, archivo o firma.

La aplicación está orientada a escenarios donde resulta importante mantener una trazabilidad documental rigurosa, incorporando:

- descripción estructurada de hechos;
- evidencias asociadas;
- cronología visual;
- generación automática de documentación.

Toda la información se almacena localmente mediante SQLite, sin necesidad de instalar un servidor de bases de datos.

---

# Funcionalidades

## Gestión de hechos

- Alta de hechos.
- Modificación.
- Eliminación.
- Clasificación mediante categorías.
- Personas implicadas.
- Lugar.
- Etiquetas.
- Impacto.
- Observaciones.

---

## Gestión de evidencias

Cada hecho puede incorporar múltiples evidencias:

- PDF
- Word
- Excel
- CSV
- imágenes
- correos electrónicos (.eml/.msg)
- HTML
- texto

Las evidencias permanecen organizadas automáticamente.

---

## Cronograma interactivo

Generación mediante **Plotly** de un cronograma narrativo donde cada hecho aparece representado visualmente.

Características:

- secuencia temporal;
- categorías diferenciadas por color;
- exportación HTML;
- navegación interactiva.

---

## Expediente documental

Generación automática de:

- PDF completo
- Expediente ZIP
- Cronograma HTML

El expediente incluye:

- índice
- hechos
- evidencias
- huellas SHA-256
- anexos
- espacio para firma

---

# Tecnologías

- Python
- Flask
- SQLite
- Plotly
- ReportLab
- Pandas
- PyWebView
- HTML5
- CSS3

---

# Estructura del proyecto

```
Bitacora/
│
├── app.py
├── requirements.txt
│
├── data/
│   └── bitacora.db
│
├── templates/
│
├── static/
│
├── uploads/
│
├── generated_pdfs/
│
└── README.md
```

---

# Instalación

Crear un entorno virtual

```bash
python -m venv .venv
```

Activar

Windows

```bash
.venv\Scripts\activate
```

Linux

```bash
source .venv/bin/activate
```

Instalar dependencias

```bash
pip install -r requirements.txt
```

Ejecutar

```bash
python app.py
```

---

# Base de datos

La aplicación utiliza SQLite.

```
data/
    bitacora.db
```

La base de datos se crea automáticamente si no existe.

---

# Exportaciones

La aplicación permite generar automáticamente:

- PDF documentado
- Expediente ZIP
- Cronograma HTML

Todo ello desde la propia interfaz.

---

# Seguridad documental

Cada evidencia incorpora:

- nombre original;
- tipo de documento;
- referencia al hecho;
- huella SHA-256 para verificación de integridad.

---

# Casos de uso

La aplicación puede emplearse para:

- bitácoras profesionales;
- seguimiento de proyectos;
- gestión de incidencias;
- documentación técnica;
- registro cronológico de acontecimientos;
- preparación de expedientes documentales.

---

# Licencia

Este proyecto se distribuye bajo la licencia MIT.

---

# Autor

**Diego Sánchez de la Fuente**

Proyecto desarrollado como herramienta de documentación cronológica y generación automática de expedientes mediante tecnologías Python.