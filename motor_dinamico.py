from __future__ import annotations

import json
import re

import ollama
from bs4 import BeautifulSoup

from tipos import Bonificacion, Hallazgo, ResultadoDinamico

_MODELO_DEFAULT = "llama3"
_MAX_HTML       = 20_000


class MotorDinamico:
    def __init__(self, html_content: str, pdf_text: str, modelo: str = _MODELO_DEFAULT):
        self.html = html_content
        self.pdf_text = pdf_text
        self.modelo = modelo
        self._hallazgos: list[Hallazgo] = []
        self._bonificaciones: list[Bonificacion] = []

    def evaluar(self) -> ResultadoDinamico:
        from sondeo_adversario import SondeoAdversario
        sondeo = SondeoAdversario(self.html, self.pdf_text, self.modelo)
        preguntas = sondeo.ejecutar()
        self._hallazgos.extend(sondeo.hallazgos)

        resumen = self._evaluar_semantica()
        self._detectar_mathml()

        return ResultadoDinamico(
            hallazgos=self._hallazgos,
            bonificaciones=self._bonificaciones,
            preguntas_adversarias=preguntas,
            resumen_semantico=resumen,
        )

    # ─── EVALUACIÓN SEMÁNTICA ──────────────────────────────────────────────────

    def _preparar_html_para_semantica(self) -> str:
        """Limpia el HTML eliminando scripts/estilos y trunca en un cierre de tag."""
        soup = BeautifulSoup(self.html, "html.parser")
        for tag in soup(["script", "style", "head"]):
            tag.decompose()
        html_limpio = str(soup)
        if len(html_limpio) <= _MAX_HTML:
            return html_limpio
        truncado = html_limpio[:_MAX_HTML]
        ultimo_cierre = truncado.rfind('>')
        return truncado[:ultimo_cierre + 1] if ultimo_cierre > 0 else truncado

    def _evaluar_semantica(self) -> str:
        """Evalúa precisión semántica, estructura lógica y accesibilidad de fórmulas."""
        html_a_evaluar = self._preparar_html_para_semantica()

        prompt = f"""Eres un experto en accesibilidad web (WCAG 2.1 nivel AA) y en tecnología
asistiva para estudiantes con discapacidad visual.

Evalúa el HTML en las tres dimensiones siguientes y devuelve ÚNICAMENTE un JSON válido
con esta estructura exacta (sin texto adicional fuera del JSON).
IMPORTANTE: Escribe todas las descripciones y resúmenes SIEMPRE EN ESPAÑOL.

{{
  "precision_semantica": {{
    "hallazgos": [
      {{"categoria": "<categoria>", "descripcion": "<desc en español>", "elemento": "<fragmento opcional>"}}
    ],
    "bonificacion_descripciones_largas": <true|false>
  }},
  "estructura_logica": {{
    "hallazgos": [
      {{"categoria": "<categoria>", "descripcion": "<desc en español>"}}
    ]
  }},
  "accesibilidad_formulas": {{
    "hallazgos": [
      {{"categoria": "<categoria>", "descripcion": "<desc en español>"}}
    ]
  }},
  "resumen": "<2-3 frases en ESPAÑOL sobre la calidad accesible general>"
}}

Categorías válidas:
- "critico_educativo": información educativa irrecuperable para lectores de pantalla
- "bloqueo_accesibilidad": contenido presente pero inaccesible con lector de pantalla
- "grave_semantico": confuso o mal estructurado, dificulta gravemente la comprensión
- "tecnico": incumplimiento técnico que no bloquea la comprensión principal
- "friccion": pequeño defecto de código o diseño sin impacto real en la lectura

EVALÚA:
1. PRECISIÓN SEMÁNTICA: ¿Los textos alt describen función y valor educativo (no "imagen" genérico)?
   ¿Hay imágenes educativas clave sin descripción útil?
2. ESTRUCTURA LÓGICA (DOM vs. visual): ¿El orden de lectura del HTML narra el contenido
   coherentemente? ¿Hay contenido visualmente ordenado pero semánticamente caótico en el DOM?
3. ACCESIBILIDAD DE FÓRMULAS: ¿Las expresiones matemáticas usan MathML, aria-label descriptivo
   o texto alternativo que transmita variables, exponentes, fracciones, sumatorios, matrices?
   ¿Puede un lector de pantalla transmitirlas correctamente?

HTML A EVALUAR:
{html_a_evaluar}"""

        try:
            resp = ollama.chat(
                model=self.modelo,
                messages=[{"role": "user", "content": prompt}],
                format="json",
            )
            raw = resp.message.content
            data = self._parsear_json(raw)
        except Exception as e:
            print(f"      [ERROR] Ollama falló en la evaluación semántica: {e}")
            return "Evaluación semántica no disponible por un error del modelo."

        if not data:
            return raw  # fallback: texto libre si el JSON no parsea

        dimensiones = [
            ("precision_semantica", "Precisión Semántica"),
            ("estructura_logica",   "Estructura Lógica"),
            ("accesibilidad_formulas", "Accesibilidad de Fórmulas"),
        ]
        for clave, etiqueta in dimensiones:
            dim = data.get(clave, {})
            if not isinstance(dim, dict):
                continue
            for h in dim.get("hallazgos", []):
                if not isinstance(h, dict):
                    continue
                self._hallazgos.append(Hallazgo(
                    categoria=h.get("categoria", "tecnico"),
                    descripcion=f"[{etiqueta}] {h.get('descripcion', '')}",
                    elemento=h.get("elemento"),
                ))

        if data.get("precision_semantica", {}).get("bonificacion_descripciones_largas"):
            self._bonificaciones.append(Bonificacion(
                nombre="Descripciones largas de contenido visual complejo",
                puntos=5,
                descripcion="El LLM detectó descripciones largas en imágenes/diagramas complejos.",
            ))

        return data.get("resumen", "")

    # ─── DETECCIÓN DE MATHML ───────────────────────────────────────────────────

    def _detectar_mathml(self) -> None:
        """Bonificación si el HTML usa elementos <math>."""
        math_tags = BeautifulSoup(self.html, "html.parser").find_all("math")
        if math_tags:
            self._bonificaciones.append(Bonificacion(
                nombre="Fórmulas en MathML",
                puntos=5,
                descripcion=f"{len(math_tags)} elemento(s) <math> detectados en el documento.",
            ))

    # ─── HELPERS ───────────────────────────────────────────────────────────────

    def _parsear_json(self, texto: str) -> dict:
        """Extrae JSON de una respuesta del LLM, tolerando texto extra alrededor."""
        try:
            parsed = json.loads(texto)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
        m = re.search(r"\{[\s\S]*\}", texto)
        if m:
            try:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
        return {}
