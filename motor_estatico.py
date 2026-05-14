from __future__ import annotations

import re
from collections import Counter
from typing import Optional

from bs4 import BeautifulSoup

from tipos import Bonificacion, Hallazgo, ResultadoEstatico


class MotorEstatico:
    def __init__(self, html_content: str):
        self.soup = BeautifulSoup(html_content, "html.parser")
        self.html_text = html_content
        self._hallazgos: list[Hallazgo] = []
        self._bonificaciones: list[Bonificacion] = []

    def evaluar(self) -> ResultadoEstatico:
        # Métricas cuantitativas (motor estático)
        self._verificar_titulo_documento()
        self._verificar_idioma()
        self._verificar_jerarquia_encabezados()
        self._verificar_landmark_main()
        self._verificar_alt_imagenes()
        self._verificar_estructura_tablas()
        self._verificar_enlaces_accesibles()
        self._verificar_ids_duplicados()
        self._verificar_contraste_color()
        self._verificar_estados_focus()

        # Bonificaciones detectables sin LLM
        self._verificar_indice_navegable()
        self._verificar_navegacion_semantica()
        self._verificar_marcado_baja_confianza()
        self._verificar_resumenes_diapositiva()

        return ResultadoEstatico(
            hallazgos=self._hallazgos,
            bonificaciones=self._bonificaciones,
        )

    # ─── CHECKS ────────────────────────────────────────────────────────────────

    def _verificar_titulo_documento(self) -> None:
        """El documento debe tener un <title> descriptivo; es lo primero que lee un lector de pantalla."""
        title_tag = self.soup.find("title")
        if not title_tag or not title_tag.get_text(strip=True):
            self._tecnico(
                "Documento sin <title>: el lector de pantalla no puede identificar "
                "la página al cargarla."
            )

    def _verificar_landmark_main(self) -> None:
        """Debe existir un landmark <main> para permitir la navegación por salto de contenido."""
        if not self.soup.find("main") and not self.soup.find(attrs={"role": "main"}):
            self._tecnico(
                "Ausencia de landmark <main> o role='main': los usuarios de lector de pantalla "
                "no pueden saltar directamente al contenido principal."
            )

    def _verificar_jerarquia_encabezados(self) -> None:
        """Jerarquía estricta: sin saltos de <h1> a <h3>, etc."""
        encabezados = self.soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])
        if not encabezados:
            self._tecnico("No se encontraron encabezados en el documento.")
            return

        niveles = [int(h.name[1]) for h in encabezados]

        if niveles[0] != 1:
            self._grave(
                f"El documento no comienza con <h1>; el primer encabezado es <h{niveles[0]}>.",
                str(encabezados[0])[:150],
            )

        for i in range(1, len(niveles)):
            if niveles[i] > niveles[i - 1] + 1:
                self._grave(
                    f"Salto de jerarquía: <h{niveles[i-1]}> seguido de "
                    f"<h{niveles[i]}> (se omite h{niveles[i-1]+1}).",
                    str(encabezados[i])[:150],
                )

    def _verificar_idioma(self) -> None:
        """El documento debe declarar el idioma con lang en <html>."""
        html_tag = self.soup.find("html")
        if not html_tag or not html_tag.get("lang"):
            self._tecnico(
                "Ausencia del atributo lang en <html>; el lector de pantalla "
                "no puede inferir el idioma del documento."
            )

    def _verificar_alt_imagenes(self) -> None:
        """Todas las imágenes de contenido deben tener atributo alt."""
        for img in self.soup.find_all("img"):
            alt = img.get("alt")
            role = img.get("role", "")
            if alt is None:
                self._accesibilidad(
                    "Imagen sin atributo alt: el lector de pantalla no puede "
                    "transmitir su contenido.",
                    str(img)[:150],
                )
            elif alt.strip() == "" and role not in ("presentation", "none"):
                # alt vacío sin rol decorativo podría ser un problema semántico
                self._tecnico(
                    "Imagen con alt vacío sin role='presentation': si tiene "
                    "valor educativo debería tener descripción.",
                    str(img)[:150],
                )

    def _verificar_estructura_tablas(self) -> None:
        """Las tablas deben tener thead, th con scope y título accesible."""
        for tabla in self.soup.find_all("table"):
            elem = str(tabla)[:150]

            if not tabla.find("thead"):
                self._grave(
                    "Tabla sin <thead>: el lector de pantalla no puede "
                    "identificar los encabezados de columna.",
                    elem,
                )

            ths = tabla.find_all("th")
            if not ths:
                self._grave(
                    "Tabla sin celdas <th>: estructura inaccesible para "
                    "lectores de pantalla.",
                    elem,
                )
            else:
                sin_scope = [
                    th for th in ths if not th.get("scope") and not th.get("id")
                ]
                if sin_scope:
                    self._tecnico(
                        f"{len(sin_scope)} celda(s) <th> sin atributo scope: "
                        "la relación encabezado→celda es ambigua.",
                        str(sin_scope[0])[:150],
                    )

            tiene_titulo = (
                tabla.find("caption")
                or tabla.get("aria-label")
                or tabla.get("aria-labelledby")
            )
            if not tiene_titulo:
                self._tecnico(
                    "Tabla sin título accesible (falta caption, aria-label "
                    "o aria-labelledby).",
                    elem,
                )

    def _verificar_enlaces_accesibles(self) -> None:
        """Los enlaces deben tener texto que describa el destino."""
        TEXTOS_VACIOS = {
            "", "aquí", "aqui", "here", "clic aquí", "clic aqui",
            "click here", "más", "mas", "more", "ver más", "ver mas",
            "leer más", "leer mas", "read more", "enlace", "link",
            "ir a", "go to", "haga clic", "pincha aquí",
        }

        for a in self.soup.find_all("a", href=True):
            texto = a.get_text(strip=True).lower()
            aria_label = (a.get("aria-label") or "").strip()
            title = (a.get("title") or "").strip()

            if not texto and not aria_label and not title:
                self._accesibilidad(
                    "Enlace sin texto accesible (texto vacío, sin aria-label "
                    "ni title): completamente inaccesible con lector de pantalla.",
                    str(a)[:150],
                )
            elif texto in TEXTOS_VACIOS and not aria_label:
                self._grave(
                    f'Enlace con texto poco descriptivo "{a.get_text(strip=True)}": '
                    "no comunica el destino al lector de pantalla.",
                    str(a)[:150],
                )

    def _verificar_ids_duplicados(self) -> None:
        """No debe haber IDs duplicados en el documento."""
        ids = [tag["id"] for tag in self.soup.find_all(id=True)]
        for id_val, count in Counter(ids).items():
            if count > 1:
                self._friccion(
                    f'ID duplicado: "{id_val}" aparece {count} veces en el documento.'
                )

    def _verificar_contraste_color(self) -> None:
        """Analiza pares color/background-color en estilos inline (WCAG AA 4.5:1)."""
        for el in self.soup.find_all(style=True):
            style = el["style"]
            fg = self._extraer_color_css(style, "color")
            bg = self._extraer_color_css(style, "background-color")
            if fg and bg:
                ratio = self._contraste_wcag(fg, bg)
                if ratio < 4.5:
                    self._tecnico(
                        f"Contraste de color insuficiente ({ratio:.2f}:1 < 4.5:1 WCAG AA).",
                        str(el)[:150],
                    )

    def _verificar_estados_focus(self) -> None:
        """Debe haber estilos :focus o :focus-visible para navegación por teclado."""
        estilos = "".join(s.get_text() for s in self.soup.find_all("style"))
        if ":focus" not in estilos and "focus-visible" not in estilos:
            self._tecnico(
                "No se detectaron estilos :focus o :focus-visible en el documento; "
                "la interactividad puede ser inaccesible para usuarios de teclado."
            )

    # ─── BONIFICACIONES ────────────────────────────────────────────────────────

    def _verificar_indice_navegable(self) -> None:
        """Detecta la presencia de un índice de navegación (+5 pts)."""
        nav = self.soup.find("nav")
        if nav and len(nav.find_all("a")) >= 2:
            self._bonificacion(
                "Índice navegable",
                5,
                "Elemento <nav> con enlaces internos detectado.",
            )
            return

        # Heurística: primera lista con anclas internas
        for lista in self.soup.find_all(["ul", "ol"]):
            anclas = [
                a for a in lista.find_all("a")
                if (a.get("href") or "").startswith("#")
            ]
            if len(anclas) >= 3:
                self._bonificacion(
                    "Índice navegable",
                    5,
                    f"Lista con {len(anclas)} anclas internas al documento detectada.",
                )
                return

    def _verificar_navegacion_semantica(self) -> None:
        """Detecta landmarks ARIA y skip-links (+3 pts)."""
        puntos = 0
        desc: list[str] = []

        LANDMARKS = ["main", "header", "footer", "nav", "aside", "section", "article"]
        encontrados = [l for l in LANDMARKS if self.soup.find(l)]
        if len(encontrados) >= 3:
            puntos += 2
            desc.append(
                f"Landmarks semánticos: {', '.join(f'<{l}>' for l in encontrados)}."
            )

        # Skip-link: primer <a> apunta a ancla interna
        primer_a = self.soup.find("a")
        if primer_a and (primer_a.get("href") or "").startswith("#"):
            puntos += 1
            desc.append("Skip-link al inicio del documento.")

        # Roles ARIA de landmark
        roles_utiles = {
            "navigation", "main", "banner", "contentinfo", "complementary", "search"
        }
        if any(
            el.get("role") in roles_utiles
            for el in self.soup.find_all(attrs={"role": True})
        ):
            puntos = min(puntos + 1, 3)
            desc.append("Roles ARIA de landmark detectados.")

        if puntos >= 2:
            self._bonificacion("Navegación semántica clara", min(puntos, 3), " ".join(desc))

    def _verificar_marcado_baja_confianza(self) -> None:
        """Detecta si el HTML señala elementos de baja confianza (+2 pts)."""
        indicadores = [
            "data-confidence", "data-review", "baja-confianza",
            "low-confidence", "needs-review", "revision-requerida",
        ]
        for ind in indicadores:
            if (
                self.soup.find(attrs={ind: True})
                or ind in self.html_text.lower()
            ):
                self._bonificacion(
                    "Marcado de baja confianza",
                    2,
                    f'Atributo/clase de baja confianza detectado: "{ind}".',
                )
                return

    def _verificar_resumenes_diapositiva(self) -> None:
        """Detecta marcado de resumen por diapositiva (+3 pts)."""
        CLAVES = ["resumen", "summary", "idea-clave", "key-idea", "slide-summary"]
        candidatos = []
        for clave in CLAVES:
            candidatos += self.soup.find_all(
                attrs={"class": lambda c, k=clave: c and k in " ".join(c).lower()}
            )
        candidatos += self.soup.find_all(attrs={"data-summary": True})

        if len(candidatos) >= 2:
            self._bonificacion(
                "Resumen por diapositiva",
                3,
                f"{len(candidatos)} secciones con marcado de resumen detectadas.",
            )

    # ─── HELPERS ───────────────────────────────────────────────────────────────

    def _accesibilidad(self, desc: str, elem: str = None) -> None:
        self._hallazgos.append(Hallazgo("bloqueo_accesibilidad", desc, elem))

    def _grave(self, desc: str, elem: str = None) -> None:
        self._hallazgos.append(Hallazgo("grave_semantico", desc, elem))

    def _tecnico(self, desc: str, elem: str = None) -> None:
        self._hallazgos.append(Hallazgo("tecnico", desc, elem))

    def _friccion(self, desc: str, elem: str = None) -> None:
        self._hallazgos.append(Hallazgo("friccion", desc, elem))

    def _bonificacion(self, nombre: str, puntos: int, desc: str) -> None:
        self._bonificaciones.append(Bonificacion(nombre, puntos, desc))

    def _extraer_color_css(self, style: str, propiedad: str) -> Optional[tuple]:
        m = re.search(rf"{propiedad}\s*:\s*([^;]+)", style, re.IGNORECASE)
        return self._parsear_color(m.group(1).strip()) if m else None

    def _parsear_color(self, valor: str) -> Optional[tuple]:
        # #RRGGBB
        m = re.match(r"#([0-9a-fA-F]{6})$", valor)
        if m:
            h = m.group(1)
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        # #RGB
        m = re.match(r"#([0-9a-fA-F]{3})$", valor)
        if m:
            h = m.group(1)
            return int(h[0] * 2, 16), int(h[1] * 2, 16), int(h[2] * 2, 16)
        # rgb(r, g, b)
        m = re.match(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", valor)
        if m:
            return int(m.group(1)), int(m.group(2)), int(m.group(3))
        # Colores nombrados básicos
        NAMED = {
            "black": (0, 0, 0), "white": (255, 255, 255),
            "red": (255, 0, 0), "blue": (0, 0, 255),
            "green": (0, 128, 0), "yellow": (255, 255, 0),
            "gray": (128, 128, 128), "grey": (128, 128, 128),
            "navy": (0, 0, 128), "maroon": (128, 0, 0),
            "purple": (128, 0, 128), "orange": (255, 165, 0),
            "silver": (192, 192, 192), "teal": (0, 128, 128),
        }
        return NAMED.get(valor.lower())

    def _contraste_wcag(self, c1: tuple, c2: tuple) -> float:
        """Ratio de contraste según algoritmo WCAG 2.x."""
        def luminancia(rgb: tuple) -> float:
            r, g, b = [x / 255 for x in rgb]
            def canal(c: float) -> float:
                return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
            return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)

        l1, l2 = sorted([luminancia(c1), luminancia(c2)], reverse=True)
        return (l1 + 0.05) / (l2 + 0.05)
