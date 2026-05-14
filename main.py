"""Evaluador HTML Accesible — punto de entrada principal.

Uso básico (solo motor estático):
    python main.py --html convertido.html

Evaluación completa con sondeo adversario (requiere Ollama en ejecución):
    python main.py --html convertido.html --pdf original.pdf

Especificar modelo Ollama distinto al predeterminado (llama3):
    python main.py --html convertido.html --pdf original.pdf --modelo mistral

Guardar reporte HTML:
    python main.py --html convertido.html --pdf original.pdf --output-html reporte.html
"""

from __future__ import annotations

import argparse
import sys


def _extraer_texto_pdf(ruta_pdf: str) -> str:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        print("[ERROR] PyMuPDF no está instalado. Ejecuta: pip install pymupdf")
        sys.exit(1)

    doc = fitz.open(ruta_pdf)
    return "\n".join(page.get_text() for page in doc)


def _construir_argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=(
            "Evalúa la calidad, accesibilidad y fidelidad de un HTML "
            "generado a partir de un PDF educativo."
        )
    )
    p.add_argument("--html", required=True, metavar="ARCHIVO",
                   help="Ruta al archivo HTML a evaluar.")
    p.add_argument("--pdf", metavar="ARCHIVO",
                   help="Ruta al PDF original (activa el motor dinámico y el sondeo adversario).")
    p.add_argument("--output-txt", metavar="ARCHIVO",
                   help="Guardar reporte de texto en este archivo.")
    p.add_argument("--output-html", metavar="ARCHIVO",
                   help="Guardar reporte HTML en este archivo.")
    p.add_argument("--modelo", metavar="NOMBRE", default="llama3",
                   help="Nombre del modelo Ollama a usar (predeterminado: llama3).")
    p.add_argument("--solo-estatico", action="store_true",
                   help="Ejecutar únicamente el motor estático (sin LLM).")
    return p.parse_args()


def main() -> int:
    args = _construir_argumentos()

    # Cargar HTML
    try:
        with open(args.html, "r", encoding="utf-8") as f:
            html_content = f.read()
    except FileNotFoundError:
        print(f"[ERROR] No se encontró el archivo HTML: {args.html}")
        return 2

    # ─── Motor estático (siempre) ──────────────────────────────────────────────
    print("\n[1/2] Motor estático: analizando código HTML...")
    from motor_estatico import MotorEstatico
    resultado_e = MotorEstatico(html_content).evaluar()
    n_h = len(resultado_e.hallazgos)
    n_b = len(resultado_e.bonificaciones)
    print(f"      >> {n_h} hallazgo{'s' if n_h != 1 else ''}, "
          f"{n_b} bonificacion{'es' if n_b != 1 else ''} detectada{'s' if n_b != 1 else ''}.")

    # ─── Motor dinámico (opcional) ─────────────────────────────────────────────
    from tipos import ResultadoDinamico
    resultado_d = ResultadoDinamico()

    if args.pdf and not args.solo_estatico:
        print("\n[2/2] Motor dinámico: evaluando con Ollama...")
        print(f"      → Modelo: {args.modelo}")
        print("      → Extrayendo texto del PDF...")
        pdf_text = _extraer_texto_pdf(args.pdf)

        print("      → Ejecutando sondeo adversario y evaluación semántica...")
        try:
            from motor_dinamico import MotorDinamico
            resultado_d = MotorDinamico(html_content, pdf_text, modelo=args.modelo).evaluar()
            n_hd = len(resultado_d.hallazgos)
            n_bd = len(resultado_d.bonificaciones)
            print(f"      >> {n_hd} hallazgo{'s' if n_hd != 1 else ''} dinámico{'s' if n_hd != 1 else ''}, "
                  f"{n_bd} bonificacion{'es' if n_bd != 1 else ''} detectada{'s' if n_bd != 1 else ''}.")
        except Exception as exc:
            print(f"\n[AVISO] Motor dinámico falló: {exc}")
            print("        Comprueba que Ollama está en ejecución y el modelo está disponible.")
            print(f"        Puedes descargarlo con: ollama pull {args.modelo}")
    else:
        print("\n[2/2] Motor dinámico omitido.")

    # ─── Puntuación ────────────────────────────────────────────────────────────
    from puntuacion import calcular_puntuacion
    puntuacion = calcular_puntuacion(resultado_e, resultado_d)

    # ─── Reporte de texto ──────────────────────────────────────────────────────
    from reporte import generar_reporte_html, generar_reporte_texto
    reporte_txt = generar_reporte_texto(resultado_e, resultado_d, puntuacion, args.html)

    print("\n" + reporte_txt)

    if args.output_txt:
        with open(args.output_txt, "w", encoding="utf-8") as f:
            f.write(reporte_txt)
        print(f"\nReporte de texto guardado en: {args.output_txt}")

    if args.output_html:
        reporte_htm = generar_reporte_html(resultado_e, resultado_d, puntuacion, args.html)
        with open(args.output_html, "w", encoding="utf-8") as f:
            f.write(reporte_htm)
        print(f"Reporte HTML guardado en: {args.output_html}")

    # Código de salida: 0 = aprobado (≥70), 1 = reprobado
    return 0 if puntuacion.total >= 70 else 1


if __name__ == "__main__":
    sys.exit(main())
