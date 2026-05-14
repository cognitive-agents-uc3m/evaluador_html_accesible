"""Sondeo adversario: evalúa si el HTML preserva la información del PDF original.

Funciona en dos fases sin depender de format='json' (que causa respuestas
con estructura libre en modelos locales):

  Fase 1 — Generación de preguntas
    Pide al LLM una lista numerada de preguntas en texto plano y las extrae con regex.

  Fase 2 — Respuesta por pregunta
    Para cada pregunta, pide una respuesta YES/NO + explicación en texto plano.
    La interpretación usa detección multi-señal (primera palabra + patrones negativos
    + longitud de la respuesta) en vez de parseo JSON.
"""

from __future__ import annotations

import re

import ollama
from bs4 import BeautifulSoup

from tipos import Hallazgo

_MAX_PDF        = 16_000   # chars del PDF enviados al generador de preguntas
_MAX_HTML_TEXTO = 20_000   # chars del HTML extraído enviados por pregunta
_N_PREGUNTAS    = 5

# Señales que indican que la información NO fue encontrada en el HTML
_SEÑALES_NO = frozenset([
    "NO_ENCONTRADO", "NOT FOUND", "NOT PRESENT", "NOT AVAILABLE",
    "NO SE ENCUENTRA", "NO CONTIENE", "NO APARECE", "NO HAY",
    "NO ESTÁ", "IS NOT", "IS NOT IN", "CANNOT FIND", "CAN'T FIND",
    "DOES NOT", "DOESN'T", "NOT MENTIONED", "NO MENTION",
])

# Primeras palabras que indican respuesta positiva
_PRIMERAS_SI = frozenset(["YES", "SÍ", "SI", "SÌ", "AFFIRMATIVE", "FOUND", "CORRECT"])

# Primeras palabras que indican respuesta negativa
_PRIMERAS_NO = frozenset(["NO", "NOPE", "NEGATIVE", "INCORRECT", "ABSENT"])


class SondeoAdversario:
    def __init__(self, html_content: str, pdf_text: str, modelo: str = "llama3"):
        self.html = html_content
        self.pdf_text = pdf_text
        self.modelo = modelo
        self._hallazgos: list[Hallazgo] = []

    # ─── API pública ───────────────────────────────────────────────────────────

    def ejecutar(self) -> list[dict]:
        """Ejecuta el sondeo completo y retorna lista de {pregunta, respuesta, encontrada}."""
        preguntas = self._generar_preguntas()
        if not preguntas:
            return []
        texto_html = self._extraer_texto_html()
        return self._responder_preguntas(preguntas, texto_html)

    @property
    def hallazgos(self) -> list[Hallazgo]:
        return list(self._hallazgos)

    # ─── FASE 1: GENERACIÓN DE PREGUNTAS ──────────────────────────────────────

    def _generar_preguntas(self) -> list[str]:
        """Pide una lista numerada de preguntas en texto plano (sin JSON)."""
        prompt = (
            "Read the following text and write exactly 5 comprehension questions "
            "IN SPANISH about specific facts, numbers, definitions, or concepts.\n\n"
            "Format — numbered list, one question per line:\n"
            "1. ¿Qué es un autoencoder?\n"
            "2. ¿Cuántas neuronas tiene la capa latente?\n"
            "(continue up to 5)\n\n"
            "Rules:\n"
            "- Each question MUST end with '?'\n"
            "- No answers, no explanations — only the 5 questions\n"
            "- Write IN SPANISH even if the source text is in English\n\n"
            f"TEXT:\n{self.pdf_text[:_MAX_PDF]}\n\n"
            "QUESTIONS IN SPANISH:"
        )
        print("      → [Sondeo] Generando preguntas desde el PDF...")
        try:
            resp = ollama.chat(
                model=self.modelo,
                messages=[{"role": "user", "content": prompt}],
            )
            preguntas = self._parsear_lista_numerada(resp.message.content)
            if not preguntas:
                print(
                    "      [AVISO] No se extrajeron preguntas.\n"
                    f"      Respuesta bruta del modelo:\n      {resp.message.content[:400]}"
                )
            return preguntas
        except Exception as e:
            print(f"      [ERROR] Fallo al generar preguntas: {e}")
            return []

    def _parsear_lista_numerada(self, texto: str) -> list[str]:
        """Extrae preguntas de una lista numerada en texto plano."""
        preguntas: list[str] = []
        for linea in texto.strip().splitlines():
            # Quitar numeración: "1. " "1) " "- " "* " etc.
            limpia = re.sub(r'^\s*\d+[.)]\s*', '', linea).strip()
            limpia = re.sub(r'^\s*[-*•]\s*', '', limpia).strip()
            if len(limpia) > 10 and '?' in limpia:
                preguntas.append(limpia)
        # Fallback: cualquier línea con '?' si el modelo no usó numeración
        if not preguntas:
            for linea in texto.strip().splitlines():
                limpia = linea.strip()
                if len(limpia) > 10 and '?' in limpia:
                    preguntas.append(limpia)
        return preguntas[:_N_PREGUNTAS]

    # ─── FASE 2: RESPUESTA POR PREGUNTA ───────────────────────────────────────

    def _extraer_texto_html(self) -> str:
        """Extrae texto legible del HTML añadiendo marcadores estructurales."""
        soup = BeautifulSoup(self.html, "html.parser")
        for tag in soup(["script", "style", "head", "nav", "footer"]):
            tag.decompose()
        for nivel in range(1, 7):
            for h in soup.find_all(f"h{nivel}"):
                h.replace_with(f" [H{nivel}: {h.get_text(strip=True)}] ")
        for img in soup.find_all("img"):
            alt = img.get("alt", "Sin descripción")
            img.replace_with(f" [IMAGEN: {alt}] ")
        for table in soup.find_all("table"):
            table.insert(0, soup.new_string(" [INICIO TABLA] "))
            table.append(soup.new_string(" [FIN TABLA] "))
        return soup.get_text(separator=" ", strip=True)[:_MAX_HTML_TEXTO]

    def _responder_preguntas(self, preguntas: list[str], texto_html: str) -> list[dict]:
        resultado: list[dict] = []
        print(f"      → [Sondeo] Respondiendo {len(preguntas)} preguntas...")
        for i, pregunta in enumerate(preguntas):
            pregunta = str(pregunta).strip()
            encontrada, respuesta = self._responder_una(pregunta, texto_html)
            marca = "OK" if encontrada else "NO ENCONTRADA"
            print(f"      → [{marca}] P{i + 1}: {pregunta[:65]}...")
            if not encontrada:
                self._hallazgos.append(Hallazgo(
                    categoria="critico_educativo",
                    descripcion=(
                        "Sondeo adversario: información del PDF no localizable en el HTML. "
                        f"Pregunta: {pregunta[:120]}"
                    ),
                    elemento=respuesta[:200],
                ))
            resultado.append({
                "pregunta": pregunta,
                "respuesta": respuesta,
                "encontrada": encontrada,
            })
        return resultado

    def _responder_una(self, pregunta: str, texto_html: str) -> tuple[bool, str]:
        """Responde una pregunta usando solo el HTML. Retorna (encontrada, texto_respuesta)."""
        prompt = (
            "Read the TEXT below carefully.\n"
            "Based ONLY on the TEXT (not your general knowledge), answer the QUESTION.\n\n"
            "Instructions:\n"
            "- Start your reply with YES if the TEXT contains the information to answer the question.\n"
            "- Start your reply with NO if the TEXT does NOT contain the information.\n"
            "- After YES or NO, write a brief explanation in Spanish.\n"
            "- Do NOT use your training knowledge — only what is written in the TEXT.\n\n"
            f"QUESTION: {pregunta}\n\n"
            f"TEXT:\n{texto_html}"
        )
        try:
            resp = ollama.chat(
                model=self.modelo,
                messages=[{"role": "user", "content": prompt}],
            )
            respuesta = resp.message.content.strip()
            return self._interpretar_respuesta(respuesta), respuesta
        except Exception as e:
            return False, f"Error en inferencia: {e}"

    def _interpretar_respuesta(self, respuesta: str) -> bool:
        """
        Determina si la respuesta indica que la información fue encontrada.
        Usa detección multi-señal para mayor robustez con modelos locales.
        """
        if not respuesta.strip():
            return False

        resp_upper = respuesta.upper()

        # 1. Señales explícitas de "no encontrado" en los primeros 200 chars
        for señal in _SEÑALES_NO:
            if señal in resp_upper[:200]:
                return False

        # 2. Primera palabra de la respuesta
        tokens = respuesta.split()
        primera = tokens[0].upper().rstrip('.,!?¡¿:"\'') if tokens else ""

        if primera in _PRIMERAS_NO:
            return False

        if primera in _PRIMERAS_SI:
            # Exigir al menos una explicación mínima (no solo "Yes.")
            return len(tokens) >= 5

        # 3. Sin señal clara en la primera palabra:
        #    una respuesta larga sugiere que el modelo encontró el contenido y lo explica.
        #    Una respuesta corta y ambigua se trata como "no encontrado".
        return len(tokens) >= 12
