<p align="center">
  <img src="docs/img/financiacion.jpg"
       alt="Logotipos del Gobierno de España, del Ministerio de Derechos Sociales, Consumo y Agenda 2030, de la Dirección General de Agenda 2030 y de la Agenda 2030"
       width="760">
</p>

Esta publicación ha sido realizada con el apoyo financiero del Ministerio de Derechos Sociales, Consumo y Agenda 2030. El contenido de dicha publicación es responsabilidad exclusiva de la entidad subvencionada y no refleja necesariamente la opinión del Ministerio de Derechos Sociales, Consumo y Agenda 2030.

Proyecto «Agentes cognitivos para una educación accesible e inclusiva en el aula universitaria» (Universidad Carlos III de Madrid, expediente 2025D373).

# Evaluador HTML Accesible

Herramienta de auditoría de accesibilidad WCAG para documentos HTML. Combina análisis estático con evaluación semántica mediante LLM local y genera un reporte puntuado.

## Características

- **Motor estático** — validación cuantitativa sin IA: `<title>`, atributo `lang`, jerarquía de encabezados, landmark `<main>`, alt text en imágenes, estructura de tablas, texto de enlaces, IDs duplicados, contraste de color (WCAG AA 4.5:1) y estilos `:focus`.
- **Motor dinámico** — evaluación semántica mediante Ollama: calidad del alt text, orden DOM, accesibilidad de fórmulas matemáticas y presencia de MathML.
- **Sondeo adversario** — compara el HTML con el PDF original para detectar pérdida de contenido.
- **Sistema de puntuación** — parte de 100 puntos con penalizaciones por categoría y bonificaciones por buenas prácticas.
- **Exportación** — reporte en texto plano o HTML accesible (incluye skip-link, landmark `<main>` y estilos `:focus`).

## Requisitos

- Python 3.10+
- [Ollama](https://ollama.com) corriendo localmente (solo para el motor dinámico)

```bash
pip install -r requirements.txt
```

Dependencias: `ollama>=0.3.0`, `beautifulsoup4>=4.12.0`, `pymupdf>=1.24.0`

## Uso

```bash
# Solo análisis estático
python main.py --html archivo.html

# Evaluación completa (requiere Ollama y el PDF original)
python main.py --html archivo.html --pdf original.pdf

# Especificar modelo (llama3 por defecto; también: mistral, gemma)
python main.py --html archivo.html --pdf original.pdf --modelo mistral

# Exportar reporte HTML
python main.py --html archivo.html --pdf original.pdf --output-html reporte.html

# Exportar reporte de texto
python main.py --html archivo.html --output-txt reporte.txt
```

El proceso devuelve código de salida `0` si la puntuación es ≥ 70, o `1` si es inferior.

## Sistema de puntuación

| Categoría | Penalización |
|---|---|
| Bloque educativo crítico | −15 pts |
| Bloque de accesibilidad | −10 pts |
| Error semántico grave | −5 pts |
| Error técnico | −2 pts |
| Fricción menor | −1 pt |

Las bonificaciones (2–5 pts) por buenas prácticas solo se aplican si no hay bloqueos críticos ni de accesibilidad.

## Estructura del proyecto

```
evaluador_html_accesible/
├── main.py               # Punto de entrada y CLI
├── motor_estatico.py     # Validación estática WCAG
├── motor_dinamico.py     # Evaluación semántica con Ollama
├── sondeo_adversario.py  # Comparación HTML vs. PDF
├── puntuacion.py         # Cálculo de la puntuación final
├── reporte.py            # Generación de reportes (texto y HTML)
├── tipos.py              # Dataclasses compartidas
└── requirements.txt
```

## Licencia

Copyright 2026 Universidad Carlos III de Madrid.

Este software se distribuye bajo la [Licencia Pública de la Unión Europea, versión 1.2 (EUPL-1.2)](LICENSE). Consulta también el fichero [NOTICE](NOTICE).
