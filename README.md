# ?? Bit芍cora Documental

> Aplicaci車n de escritorio desarrollada en **Python + Flask + SQLite** para la documentaci車n estructurada de hechos, gesti車n de evidencias y generaci車n de expedientes documentales.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-3.x-black.svg)
![SQLite](https://img.shields.io/badge/SQLite-Database-blue.svg)
![Plotly](https://img.shields.io/badge/Plotly-Interactive-green.svg)
![ReportLab](https://img.shields.io/badge/PDF-ReportLab-red.svg)

---

# Descripci車n

Bit芍cora Documental permite registrar cronol車gicamente hechos relevantes junto con sus evidencias documentales, generando posteriormente expedientes completos preparados para su revisi車n, archivo o firma.

La aplicaci車n est芍 orientada a escenarios donde resulta importante mantener una trazabilidad documental rigurosa, incorporando:

- descripci車n estructurada de hechos;
- evidencias asociadas;
- cronolog赤a visual;
- generaci車n autom芍tica de documentaci車n.

Toda la informaci車n se almacena localmente mediante SQLite, sin necesidad de instalar un servidor de bases de datos.

---

# Funcionalidades

## Gesti車n de hechos

- Alta de hechos.
- Modificaci車n.
- Eliminaci車n.
- Clasificaci車n mediante categor赤as.
- Personas implicadas.
- Lugar.
- Etiquetas.
- Impacto.
- Observaciones.

---

## Gesti車n de evidencias

Cada hecho puede incorporar m迆ltiples evidencias:

- PDF
- Word
- Excel
- CSV
- im芍genes
- correos electr車nicos (.eml/.msg)
- HTML
- texto

Las evidencias permanecen organizadas autom芍ticamente.

---

## Cronograma interactivo

Generaci車n mediante **Plotly** de un cronograma narrativo donde cada hecho aparece representado visualmente.

Caracter赤sticas:

- secuencia temporal;
- categor赤as diferenciadas por color;
- exportaci車n HTML;
- navegaci車n interactiva.

---

## Expediente documental

Generaci車n autom芍tica de:

- PDF completo
- Expediente ZIP
- Cronograma HTML

El expediente incluye:

- 赤ndice
- hechos
- evidencias
- huellas SHA-256
- anexos
- espacio para firma

---

# Tecnolog赤as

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
岫
念岸岸 app.py
念岸岸 requirements.txt
岫
念岸岸 data/
岫   弩岸岸 bitacora.db
岫
念岸岸 templates/
岫
念岸岸 static/
岫
念岸岸 uploads/
岫
念岸岸 generated_pdfs/
岫
弩岸岸 README.md
```

---

# Instalaci車n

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

La aplicaci車n utiliza SQLite.

```
data/
    bitacora.db
```

La base de datos se crea autom芍ticamente si no existe.

---

# Exportaciones

La aplicaci車n permite generar autom芍ticamente:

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
- huella SHA-256 para verificaci車n de integridad.

---

# Casos de uso

La aplicaci車n puede emplearse para:

- bit芍coras profesionales;
- seguimiento de proyectos;
- gesti車n de incidencias;
- documentaci車n t谷cnica;
- registro cronol車gico de acontecimientos;
- preparaci車n de expedientes documentales.

---


# Generaci車n del EXE con Pyinstaller

El ejecutable se crea desde un enviroment virtual con la m赤nima cantidad de librerias necesarias ejecutando lo siguiente:

```bash
pyinstaller --onedir --noconsole --clean --name Bitacora_Expediente --add-data "templates;templates" --add-data "static;static" --add-data "data;data" --collect-all pythonnet --collect-all clr_loader --collect-all webview --collect-all reportlab --collect-all plotly --collect-all kaleido --hidden-import clr --hidden-import pythonnet --hidden-import clr_loader --hidden-import webview.platforms.winforms --exclude-module tensorflow --exclude-module torch --exclude-module torchvision --exclude-module torchaudio --exclude-module scipy --exclude-module sklearn --exclude-module matplotlib --exclude-module seaborn --exclude-module IPython --exclude-module jupyter --exclude-module notebook --exclude-module jupyterlab --exclude-module numba --exclude-module llvmlite --exclude-module cv2 --exclude-module PyQt5 --exclude-module PyQt6 --exclude-module PySide2 --exclude-module PySide6 --exclude-module pytest app.py
```


# Licencia

Este proyecto se distribuye bajo la licencia MIT.

---

# Autor

**Diego S芍nchez de la Fuente**

Proyecto desarrollado como herramienta de documentaci車n cronol車gica y generaci車n autom芍tica de expedientes mediante tecnolog赤as Python.