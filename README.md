# Bitácora Documental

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

![Pantallazo de la App](https://github.com/diegosanfuen/expediente_bitacora/blob/main/imagenes/Imagen_1.png)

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
¦
+-- app.py
+-- requirements.txt
¦
+-- data/
¦   +-- bitacora.db
¦
+-- templates/
¦
+-- static/
¦
+-- uploads/
¦
+-- generated_pdfs/
¦
+-- README.md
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


# Generación del EXE con Pyinstaller

El ejecutable se crea desde un enviroment virtual con la mínima cantidad de librerías necesarias ejecutando lo siguiente:

```bash
pyinstaller --onedir --noconsole --clean --name Bitacora_Expediente --add-data "templates;templates" --add-data "static;static" --add-data "data;data" --collect-all pythonnet --collect-all clr_loader --collect-all webview --collect-all reportlab --collect-all plotly --collect-all kaleido --hidden-import clr --hidden-import pythonnet --hidden-import clr_loader --hidden-import webview.platforms.winforms --exclude-module tensorflow --exclude-module torch --exclude-module torchvision --exclude-module torchaudio --exclude-module scipy --exclude-module sklearn --exclude-module matplotlib --exclude-module seaborn --exclude-module IPython --exclude-module jupyter --exclude-module notebook --exclude-module jupyterlab --exclude-module numba --exclude-module llvmlite --exclude-module cv2 --exclude-module PyQt5 --exclude-module PyQt6 --exclude-module PySide2 --exclude-module PySide6 --exclude-module pytest app.py
```


# Licencia

Este proyecto se distribuye bajo la licencia MIT.

---

# Autor

**Diego Sánchez de la Fuente**

Proyecto desarrollado como herramienta de documentación cronológica y generación automática de expedientes mediante tecnologías Python.

