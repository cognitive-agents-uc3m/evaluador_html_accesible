from __future__ import annotations

from datetime import datetime

from tipos import Hallazgo, Puntuacion, ResultadoDinamico, ResultadoEstatico

_CATEGORIAS = {
    "critico_educativo":     ("BLOQUEO CRITICO EDUCATIVO",   -15, "[ CRIT ]"),
    "bloqueo_accesibilidad": ("BLOQUEO DE ACCESIBILIDAD",    -10, "[ BLOQ ]"),
    "grave_semantico":       ("ERROR GRAVE SEMANTICO",         -5, "[ GRAV ]"),
    "tecnico":               ("ERROR TECNICO",                 -2, "[ TECN ]"),
    "friccion":              ("FRICCION MENOR",                -1, "[ FRIC ]"),
}

_ORDEN_CATS = [
    "critico_educativo",
    "bloqueo_accesibilidad",
    "grave_semantico",
    "tecnico",
    "friccion",
]


def generar_reporte_texto(
    resultado_e: ResultadoEstatico,
    resultado_d: ResultadoDinamico,
    puntuacion: Puntuacion,
    nombre_archivo: str = "documento.html",
) -> str:
    L: list[str] = []

    def linea(texto: str = "") -> None:
        L.append(texto)

    def separador(char: str = "-", ancho: int = 70) -> None:
        L.append(char * ancho)

    # ─── Cabecera ──────────────────────────────────────────────────────────────
    separador("=")
    linea("  EVALUADOR DE HTML ACCESIBLE")
    linea(f"  Archivo  : {nombre_archivo}")
    linea(f"  Fecha    : {datetime.now().strftime('%Y-%m-%d  %H:%M')}")
    separador("=")

    # ─── Puntuación ────────────────────────────────────────────────────────────
    linea()
    nivel = _nivel(puntuacion.total)
    linea(f"  PUNTUACION FINAL : {puntuacion.total} / 100   {nivel}")
    linea()

    todos_hallazgos: list[Hallazgo] = (
        list(resultado_e.hallazgos) + list(resultado_d.hallazgos)
    )

    # Resumen rápido por categoría
    resumen_cats: dict[str, int] = {}
    for h in todos_hallazgos:
        resumen_cats[h.categoria] = resumen_cats.get(h.categoria, 0) + 1

    for cat in _ORDEN_CATS:
        if cat in resumen_cats:
            label, pts, _ = _CATEGORIAS[cat]
            n = resumen_cats[cat]
            linea(f"    {pts:+4d} pts x {n:2d}  => {label}")

    # ─── Hallazgos detallados ──────────────────────────────────────────────────
    if todos_hallazgos:
        linea()
        separador()
        linea("  HALLAZGOS DETALLADOS")
        separador()

        por_cat: dict[str, list[Hallazgo]] = {}
        for h in todos_hallazgos:
            por_cat.setdefault(h.categoria, []).append(h)

        for cat in _ORDEN_CATS:
            if cat not in por_cat:
                continue
            label, pts, tag = _CATEGORIAS[cat]
            linea()
            linea(f"  {tag}  {label}  ({pts:+d} pts c/u)")
            for h in por_cat[cat]:
                linea(f"    * {h.descripcion}")
                if h.elemento:
                    fragmento = h.elemento[:90].replace("\n", " ")
                    sufijo = "..." if len(h.elemento) > 90 else ""
                    linea(f"      >> {fragmento}{sufijo}")

    # ─── Bonificaciones ────────────────────────────────────────────────────────
    todas_bonificaciones = list(resultado_e.bonificaciones) + list(resultado_d.bonificaciones)
    if todas_bonificaciones:
        linea()
        separador()
        linea("  BONIFICACIONES")
        separador()
        for b in todas_bonificaciones:
            if b.aplicada:
                linea(f"    [+{b.puntos:2d}] {b.nombre}")
                if b.descripcion:
                    linea(f"          {b.descripcion}")
            else:
                linea(f"    [  0] {b.nombre}  (bloqueada - existen bloqueos criticos)")

    # Sondeo adversario
    if resultado_d.preguntas_adversarias:
        linea()
        separador()
        linea("  SONDEO ADVERSARIO - FIDELIDAD DE CONTENIDO")
        separador()
        ok = sum(1 for r in resultado_d.preguntas_adversarias if r.get("encontrada", True))
        total_p = len(resultado_d.preguntas_adversarias)
        linea(f"  Preguntas respondidas correctamente: {ok}/{total_p}")
        linea()
        for i, r in enumerate(resultado_d.preguntas_adversarias, 1):
            encontrada = r.get("encontrada", True)
            marca = "OK " if encontrada else "NO "
            pregunta  = r.get("pregunta", "")
            respuesta = r.get("respuesta", "")
            linea(f"  {i}. [{marca}] {pregunta}")
            if respuesta:
                resp_corta = respuesta[:200]
                sufijo = "..." if len(respuesta) > 200 else ""
                linea(f"        R: {resp_corta}{sufijo}")
            if not encontrada:
                linea("        >> Informacion NO localizada en el HTML.")

    # Resumen semantico LLM
    if resultado_d.resumen_semantico:
        linea()
        separador()
        linea("  EVALUACION SEMANTICA (MOTOR DINAMICO)")
        separador()
        for frase in resultado_d.resumen_semantico.split(". "):
            frase = frase.strip()
            if frase:
                linea(f"  {frase}{'.' if not frase.endswith('.') else ''}")

    linea()
    separador("=")
    return "\n".join(L)


def generar_reporte_html(
    resultado_e: ResultadoEstatico,
    resultado_d: ResultadoDinamico,
    puntuacion: Puntuacion,
    nombre_archivo: str = "documento.html",
) -> str:
    """Genera un reporte en HTML navegable y accesible."""

    todos_hallazgos: list[Hallazgo] = (
        list(resultado_e.hallazgos) + list(resultado_d.hallazgos)
    )
    todas_bonificaciones = list(resultado_e.bonificaciones) + list(resultado_d.bonificaciones)

    nivel = _nivel(puntuacion.total)
    color_score = "#2e7d32" if puntuacion.total >= 80 else (
        "#f57c00" if puntuacion.total >= 60 else "#c62828"
    )

    hallazgos_html = ""
    por_cat: dict[str, list[Hallazgo]] = {}
    for h in todos_hallazgos:
        por_cat.setdefault(h.categoria, []).append(h)

    COLORES_CAT = {
        "critico_educativo":     "#c62828",
        "bloqueo_accesibilidad": "#e65100",
        "grave_semantico":       "#f9a825",
        "tecnico":               "#1565c0",
        "friccion":              "#616161",
    }

    for cat in _ORDEN_CATS:
        if cat not in por_cat:
            continue
        label, pts, _ = _CATEGORIAS[cat]
        color = COLORES_CAT.get(cat, "#000")
        items = "".join(
            f"<li><strong>{h.descripcion}</strong>"
            + (f"<br><code>{_esc(h.elemento[:120])}</code>" if h.elemento else "")
            + "</li>"
            for h in por_cat[cat]
        )
        hallazgos_html += f"""
        <section aria-label="{label}">
          <h3 style="color:{color}">{label} ({pts:+d} pts)</h3>
          <ul>{items}</ul>
        </section>"""

    bonif_html = "".join(
        f'<li>{"✓" if b.aplicada else "✗ (bloqueada)"} '
        f'<strong>+{b.puntos} pts</strong> — {_esc(b.nombre)}'
        f"{f': {_esc(b.descripcion)}' if b.descripcion else ''}</li>"
        for b in todas_bonificaciones
    )

    sondeo_html = ""
    if resultado_d.preguntas_adversarias:
        ok = sum(1 for r in resultado_d.preguntas_adversarias if r.get("encontrada", True))
        total_p = len(resultado_d.preguntas_adversarias)
        items_sondeo = ""
        for i, r in enumerate(resultado_d.preguntas_adversarias, 1):
            encontrada = r.get("encontrada", True)
            icono  = "✓" if encontrada else "✗"
            color  = "#2e7d32" if encontrada else "#c62828"
            etiq   = "ENCONTRADA" if encontrada else "NO ENCONTRADA"
            pregunta  = _esc(r.get("pregunta", ""))
            respuesta = _esc(r.get("respuesta", ""))
            resp_html = (
                f'<blockquote style="margin:.4rem 0 .4rem 1rem;'
                f'border-left:3px solid {"#aaa" if encontrada else "#c62828"};'
                f'padding-left:.6rem;color:#444;font-size:.9em">{respuesta}</blockquote>'
                if respuesta else ""
            )
            items_sondeo += (
                f'<li style="margin:.8rem 0">'
                f'<span style="color:{color};font-weight:bold">{icono} {etiq}</span> '
                f'— <strong>P{i}:</strong> {pregunta}'
                f'{resp_html}</li>'
            )
        sondeo_html = (
            f'<section aria-label="Sondeo Adversario">'
            f'<h2>Sondeo Adversario — Fidelidad de Contenido</h2>'
            f'<p>Preguntas respondidas correctamente: '
            f'<strong>{ok}/{total_p}</strong></p>'
            f'<ol>{items_sondeo}</ol>'
            f'</section>'
        )

    semantica_html = ""
    if resultado_d.resumen_semantico:
        semantica_html = (
            f"<h2>Evaluación Semántica (LLM)</h2>"
            f"<p>{_esc(resultado_d.resumen_semantico)}</p>"
        )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>Reporte de Accesibilidad — {_esc(nombre_archivo)}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; color: #1a1a1a; background: #fff; }}
    h1 {{ border-bottom: 2px solid #333; padding-bottom: .5rem; }}
    h2 {{ margin-top: 2rem; }}
    .score {{ font-size: 3rem; font-weight: bold; color: {color_score}; }}
    section {{ margin: 1.5rem 0; }}
    code {{ background: #f5f5f5; padding: .1em .3em; border-radius: 3px; font-size: .85em; word-break: break-all; }}
    ul {{ padding-left: 1.5rem; }}
    li {{ margin: .4rem 0; }}
    a:focus, button:focus {{ outline: 3px solid #005fcc; outline-offset: 2px; }}
    .skip-link {{ position: absolute; left: -999px; top: auto; width: 1px; height: 1px; overflow: hidden; }}
    .skip-link:focus {{ position: static; width: auto; height: auto; padding: .5rem 1rem; background: #005fcc; color: #fff; font-weight: bold; text-decoration: none; }}
  </style>
</head>
<body>
  <a class="skip-link" href="#contenido-principal">Saltar al contenido principal</a>
  <header>
    <h1>Reporte de Accesibilidad HTML</h1>
    <p><strong>Archivo:</strong> {_esc(nombre_archivo)}</p>
    <p><strong>Fecha:</strong> {datetime.now().strftime("%Y-%m-%d %H:%M")}</p>
  </header>

  <main id="contenido-principal">
    <section aria-label="Puntuación">
      <h2>Puntuación Final</h2>
      <p class="score" aria-label="Puntuación: {puntuacion.total} sobre 100">{puntuacion.total} / 100</p>
      <p>{nivel}</p>
    </section>

    <section aria-label="Hallazgos">
      <h2>Hallazgos</h2>
      {hallazgos_html if hallazgos_html else "<p>Sin hallazgos detectados.</p>"}
    </section>

    <section aria-label="Bonificaciones">
      <h2>Bonificaciones</h2>
      {f"<ul>{bonif_html}</ul>" if bonif_html else "<p>Sin bonificaciones detectadas.</p>"}
    </section>

    {sondeo_html}
    {semantica_html}
  </main>
</body>
</html>"""


# ─── Utilidades ────────────────────────────────────────────────────────────────

def _nivel(score: int) -> str:
    if score >= 90:
        return "EXCELENTE — Documento altamente accesible"
    if score >= 75:
        return "BUENO — Accesible con mejoras menores"
    if score >= 60:
        return "ACEPTABLE — Requiere revisión"
    if score >= 40:
        return "DEFICIENTE — Barreras significativas para lectores de pantalla"
    return "CRÍTICO — Documento inutilizable con tecnología asistiva"


def _esc(texto) -> str:
    if texto is None:
        return ""
    texto = str(texto)
    if not texto:
        return ""
    return (
        texto.replace("&", "&amp;")
             .replace("<", "&lt;")
             .replace(">", "&gt;")
             .replace('"', "&quot;")
    )
