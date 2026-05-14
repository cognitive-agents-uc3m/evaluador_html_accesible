from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Hallazgo:
    """Representa un problema encontrado durante la evaluación."""
    # critico_educativo | bloqueo_accesibilidad | grave_semantico | tecnico | friccion
    categoria: str
    descripcion: str
    elemento: Optional[str] = None


@dataclass
class Bonificacion:
    """Representa una buena práctica detectada que suma puntos."""
    nombre: str
    puntos: int
    descripcion: str = ''
    aplicada: bool = True


@dataclass
class ResultadoEstatico:
    hallazgos: list = field(default_factory=list)       # list[Hallazgo]
    bonificaciones: list = field(default_factory=list)  # list[Bonificacion]


@dataclass
class ResultadoDinamico:
    hallazgos: list = field(default_factory=list)             # list[Hallazgo]
    bonificaciones: list = field(default_factory=list)        # list[Bonificacion]
    preguntas_adversarias: list = field(default_factory=list) # list[dict]
    resumen_semantico: str = ''


@dataclass
class Puntuacion:
    total: int = 100
    desglose: list = field(default_factory=list)  # list[dict]
